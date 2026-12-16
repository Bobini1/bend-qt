"""Select relocatable Qt libraries, plugins and helpers using native dependency and SPDX data."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from package_target import is_macos
from qt_licenses import Inventory, allows
from runtime_layout import elf_target, framework_files, is_native_magic, module_binary, target_for_kit


def elf_dependencies(path):
    result = subprocess.run(['readelf', '-d', str(path)], text=True, capture_output=True)
    if result.returncode:
        raise ValueError('Cannot inspect a runtime ELF: ' + str(path) + '\n' + result.stderr)
    return re.findall(r'\(NEEDED\).*\[(.*?)\]', result.stdout)


def macho_links(path, arch):
    tool = shutil.which('otool') or shutil.which('llvm-otool') or shutil.which('llvm-otool-19')
    if not tool:
        raise ValueError('Inspecting macOS Qt runtime dependencies requires otool or llvm-otool')
    output = subprocess.run([tool, '-arch', arch, '-l', str(path)], check=True,
                            text=True, capture_output=True).stdout
    commands = re.split(r'^Load command \d+\s*$', output, flags=re.M)[1:]
    if not commands:
        raise ValueError(f'No Mach-O load commands for {arch} in {path}')
    libraries, rpaths = [], []
    for command in commands:
        match = re.search(r'^\s*cmd (LC_\w+)$', command, re.M)
        if not match:
            continue
        if match[1] == 'LC_RPATH':
            rpaths.append(re.search(r'^\s*path (.+) \(offset \d+\)$', command, re.M)[1])
        elif match[1] in ('LC_LOAD_DYLIB', 'LC_LOAD_WEAK_DYLIB', 'LC_REEXPORT_DYLIB',
                          'LC_LAZY_LOAD_DYLIB', 'LC_LOAD_UPWARD_DYLIB'):
            libraries.append(re.search(r'^\s*name (.+) \(offset \d+\)$', command, re.M)[1])
    return libraries, rpaths


def kit_dependency(qt, path, library, rpaths):
    """Resolve relocatable load paths, accepting system dependencies separately."""
    if library.startswith('/'):
        # Qt's optional SQL/database plugins can link external client kits,
        # e.g. the PostgreSQL driver loads libpq from Postgres.app.
        if ('.framework/' in library and '/Qt' in library) or Path(library).name.startswith('libQt'):
            raise ValueError(f'Qt dependency has a non-relocatable install name in {path}: {library}')
        return None
    if library.startswith('@rpath/'):
        relative = library.removeprefix('@rpath/')
        candidates = [qt / 'lib' / relative]
        for rpath in rpaths:
            if rpath == '@loader_path' or rpath.startswith('@loader_path/'):
                candidates.append(path.parent / rpath.removeprefix('@loader_path').lstrip('/') / relative)
    elif library.startswith('@loader_path/'):
        candidates = [path.parent / library.removeprefix('@loader_path/')]
    elif library.startswith('@executable_path/') and '.app/' in path.as_posix():
        candidates = [path.parent / library.removeprefix('@executable_path/')]
    else:
        raise ValueError(f'Unexpected macOS runtime install name in {path}: {library}')
    return next((p for p in candidates if p.is_file()), candidates[0])


def runtime_roots(qt, mac):
    if mac:
        libraries = [module_binary(qt, framework.stem) for framework in (qt / 'lib').glob('*.framework')]
        # Signed frameworks may contain helper apps, XPC services or private
        # libraries. Discover executable images irrespective of the extension.
        for p in framework_files(qt):
            if p.is_file() and not p.is_symlink() and p.suffix not in ('.a', '.o'):
                with p.open('rb') as binary:
                    if is_native_magic(binary.read(4)):
                        libraries.append(p)
        suffix = '*.dylib'
    else:
        libraries = list((qt / 'lib').glob('libQt6*.so*'))
        if (helper := qt / 'libexec/QtWebEngineProcess').is_file():
            libraries.append(helper)
        suffix = '*.so'
    lazy = '*.dylib' if mac else '*.so*'
    for prefix in ('libav', 'libsw'):
        libraries.extend((qt / 'lib').glob(prefix + lazy))
    for top in ('plugins', 'qml'):
        libraries.extend((qt / top).rglob(suffix))
    return sorted(set(libraries))


def select(qt, flavor, *, supplements=None, target=None):
    """Inventory runtime binaries, preloading order and unresolved evidence.

    A supplemental row must pin bytes, license, source and notice files. This
    accommodates Qt installer files omitted from its SPDX file inventory, while
    retaining an explicit, reviewable boundary for those exceptions.
    """
    qt = Path(qt).resolve(); inventory = Inventory(qt)
    target = target_for_kit(qt, target)
    mac = is_macos(target)
    supplements = supplements or {}
    records, aliases, excluded, unknown, system = {}, {}, [], [], set()
    links, paths = {}, {}
    roots = runtime_roots(qt, mac)
    pending = roots.copy()
    while pending:
        path = pending.pop()
        if not path.is_file():
            continue
        resolved = path.resolve()
        if not resolved.is_relative_to(qt):
            raise ValueError('A runtime binary escapes the installation: ' + str(path))
        relative = resolved.relative_to(qt).as_posix()
        if relative in paths:
            continue
        paths[relative] = resolved
        if mac:
            libraries, rpaths = macho_links(resolved, target.removeprefix('macos-'))
            linked = [(name, kit_dependency(qt, resolved, name, rpaths)) for name in libraries]
        else:
            if elf_target(resolved) != target:
                raise ValueError(f'Wrong architecture for {target} runtime binary: {resolved}')
            linked = [(name, qt / 'lib' / name) for name in elf_dependencies(resolved)]
        links[relative] = linked
        for library, dependency in linked:
            if dependency is not None and dependency.is_file():
                pending.append(dependency)
    for relative, resolved in sorted(paths.items()):
        evidence = inventory.files.get(relative)
        if evidence:
            decision = allows(evidence['expression'], flavor)
            if decision is False:
                excluded.append(dict(path=relative, expression=evidence['expression'])); continue
            if decision is not True:
                unknown.append(dict(path=relative, reason='Unknown binary license expression', evidence=evidence)); continue
            row = inventory.binary(relative, flavor)
        else:
            row = supplements.get(relative)
            if not row:
                unknown.append(dict(path=relative, reason='No binary SPDX or reviewed supplemental evidence')); continue
            required = ('sha256', 'expression', 'source', 'notices')
            if any(not row.get(key) for key in required):
                raise ValueError('Incomplete runtime license supplement for ' + relative)
            if allows(row['expression'], flavor) is not True:
                excluded.append(dict(path=relative, expression=row['expression'])); continue
            if hashlib.sha256(resolved.read_bytes()).hexdigest() != row['sha256']:
                raise ValueError('Supplemental runtime binary changed: ' + relative)
            for notice in row['notices']:
                text = Path(notice['file']).read_bytes()
                if not text or hashlib.sha256(text).hexdigest() != notice['sha256']:
                    raise ValueError('Runtime license notice changed: ' + notice['file'])
            row = dict(row, path=relative, supplemental=True)
        records[relative] = row
    # Framework/.app symlinks preserve the original signed bundle layout
    # (including symlinks to directories) and are emitted separately.
    candidates = [*(p for p in roots if '.framework/' not in p.as_posix()),
                  *(qt / 'lib').glob('*.dylib' if mac else '*.so*')]
    for path in candidates:
        if path.is_symlink() and path.resolve().is_relative_to(qt):
            destination = path.resolve().relative_to(qt).as_posix()
            if destination in records:
                aliases[path.relative_to(qt).as_posix()] = destination
    missing, dependencies = [], {}
    rejected = {row['path'] for row in excluded}
    # A permissively licensed adapter can still require a GPL-only module.
    # For example QtCanvas2D depends on QtCanvasPainter, and the QML spatial
    # audio adapter depends on Quick3D. Exclude that entire dependent closure.
    while True:
        dropped = []
        for name in records:
            denied = [library for library, dependency in links[name] if dependency is not None
                      and dependency.is_file() and dependency.resolve().relative_to(qt).as_posix() in rejected]
            if denied:
                dropped.append(name)
                excluded.append(dict(path=name, expression=records[name]['expression'],
                                     reason='Depends on a license-excluded runtime', dependencies=denied))
        if not dropped:
            break
        for name in dropped:
            rejected.add(name); del records[name]
    aliases = {alias: target for alias, target in aliases.items() if target in records}
    for name in sorted(records):
        dependencies[name] = []
        for library, kit_path in links[name]:
            if kit_path is not None and kit_path.is_file():
                child = kit_path.resolve().relative_to(qt).as_posix()
                if child not in records:
                    missing.append(dict(file=name, library=library, target=child))
                else:
                    dependencies[name].append(child)
            elif (mac and kit_path is not None) or library.startswith('libQt6'):
                missing.append(dict(file=name, library=library, reason='Native dependency is absent from the kit'))
            else:
                system.add(library)
    order, active, visited = [], set(), set()

    def visit(name):
        if name in visited:
            return
        if name in active:
            raise ValueError('Cyclic native runtime dependencies: ' + name)
        active.add(name)
        for dependency in dependencies[name]:
            visit(dependency)
        active.remove(name); visited.add(name)
        # FFmpeg and its stubs are optional dlopen backends. Qt initializes
        # their external symbol resolvers before using them, so eager NOW
        # loading can fail even though normal Qt Multimedia loading works.
        if mac:
            preload = name.startswith('lib/') and '/Helpers/' not in name
        else:
            preload = ((name.startswith('lib/libQt6') and not name.startswith('lib/libQt6FFmpegStub'))
                       or re.match(r'lib/libicu(?:data|i18n|uc)\.so', name))
        if preload:
            order.append(name)

    for name in sorted(records):
        visit(name)
    module_paths = {}
    for module in inventory.modules:
        library = module_binary(qt, module)
        if library.is_file() and (name := library.resolve().relative_to(qt).as_posix()) in records:
            module_paths[module] = name
    return dict(schema=1, flavor=flavor, target=target, module_paths=module_paths, files=records, aliases=aliases, dependencies=dependencies,
                excluded=list({row['path']: row for row in excluded}.values()),
                unknown=list({row['path']: row for row in unknown}.values()),
                unresolved_dependencies=missing, preload_order=order,
                system_dependencies=sorted(system), evidence_sha256=inventory.evidence,
                binary_selection_complete=not unknown and not missing,
                boundary='Native runtime binaries only; QML source/resources, notices and corresponding source archives must also be selected before release')


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qt-root', type=Path, required=True)
    parser.add_argument('--flavor', choices=('lgpl', 'gpl'), required=True)
    parser.add_argument('--supplements', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    supplements = json.loads(args.supplements.read_text()) if args.supplements else None
    result = select(args.qt_root, args.flavor, supplements=supplements)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(f'Runtime {args.flavor}: {len(result["files"])} binaries, '
          f'{len(result["excluded"])} excluded, {len(result["unknown"])} missing license evidence, '
          f'{len(result["unresolved_dependencies"])} unresolved dependencies')


if __name__ == '__main__':
    main()
