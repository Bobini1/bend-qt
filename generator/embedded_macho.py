"""Build a native macOS installed-frameworks payload using Apple's native linker."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import struct
import subprocess
import sys
from functools import lru_cache

from backend import command, compiler_flags, toolchain_flags, use_shards
from embedded_elf import EXPORTS
from package_target import host


FRAMEWORK = re.compile(r'@rpath/(Qt[A-Za-z0-9]+)\.framework/Versions/([A-Za-z0-9]+)/\1')
SYSTEM = re.compile(r'/usr/lib/[A-Za-z0-9.+_-]+\.dylib|'
                    r'/System/Library/Frameworks/([A-Za-z0-9_]+)\.framework/Versions/[A-Za-z0-9]+/\1')


def install_name(objects):
    # dyld can coalesce images by install name. Give independently generated
    # native partitions distinct identities even when several share a process.
    digest = hashlib.sha256()
    for obj in objects:
        with obj.open('rb') as binary:
            digest.update(hashlib.file_digest(binary, 'sha256').digest())
    return f'@rpath/bend-qt-{digest.hexdigest()}.dylib'


@lru_cache(maxsize=1)
def llvm_bin():
    if os.environ.get('BQT_LIBCLANG'):
        return Path(os.environ['BQT_LIBCLANG']).parent.parent / 'bin'
    return Path(command(['llvm-config', '--bindir']).stdout.strip())


def library_names(path, tools, arch):
    output = command([tools / 'llvm-otool', '-arch', arch, '-L', path]).stdout
    return re.findall(r'^\s+(.+?) \(compatibility version ', output, re.M)


def qt_frameworks(qt, modules, tools, arch):
    """Use install names from the requested architecture slice, including in universal Qt kits."""
    root = (qt / 'lib').resolve()
    ordered, seen = [], set()

    def visit(module):
        if module in seen:
            return
        if not re.fullmatch(r'Qt[A-Za-z0-9]+', module):
            raise ValueError(f'Invalid Qt framework name: {module}')
        seen.add(module)
        binary = root / (module + '.framework') / module
        if not binary.is_file() or not binary.resolve().is_relative_to(root):
            raise ValueError(f'Missing Qt framework in the selected kit: {binary}')
        install_names = library_names(binary, tools, arch)
        if not install_names or not (own := FRAMEWORK.fullmatch(install_names[0])) or own[1] != module:
            raise ValueError(f'Unexpected framework install name in {binary}: {install_names[:1]}')
        for dependency in install_names[1:]:
            linked = FRAMEWORK.fullmatch(dependency)
            if linked:
                visit(linked[1])
            elif dependency.startswith('@rpath/Qt') and '.framework/' in dependency:
                raise ValueError(f'Unexpected Qt framework dependency in {binary}: {dependency}')
        ordered.append(install_names[0])

    for module in modules:
        visit(module)
    return ordered


def sdk_frameworks(qt, frameworks):
    # Public inline Qt APIs can reference system framework symbols directly.
    # Take the link interface from each target in this kit, excluding plugins.
    names, files = set(), []
    for install in frameworks:
        module = FRAMEWORK.fullmatch(install)[1]
        package = 'Qt6' + module[2:]
        metadata = qt / 'lib/cmake' / package / (package + 'Targets.cmake')
        files.append(metadata)
        for value in re.findall(r'INTERFACE_LINK_LIBRARIES\s+"([^"]*)"', metadata.read_text()):
            names.update(re.findall(r'(?:^|;)-framework ([A-Za-z0-9_]+)(?=;|$)', value))
    return sorted(names), files


def linker_inputs(path):
    # Apple's -dependency_info emits (opcode byte, NUL-terminated string)
    # records. 0x10 denotes an actual input, including SDK linker stubs.
    data = path.read_bytes()
    inputs, position = [], 0
    while position < len(data):
        end = data.index(b'\0', position + 1)
        if data[position] == 0x10:
            inputs.append(Path(os.fsdecode(data[position + 1:end])))
        position = end + 1
    if not inputs:
        raise ValueError(f'No input files recorded by the macOS linker in {path}')
    return inputs


def validate(native, frameworks, tools, expected_id, arch):
    """Check the final signed image that dyld will actually map."""
    with native.open('rb') as binary:
        header = binary.read(32)
    # Accept the baseline subtype for each target, excluding arm64e and x86_64h.
    # The high capability bit CPU_SUBTYPE_LIB64 may be set on x86_64 dylibs.
    baseline = {'arm64': (0x0100000c, 0), 'x86_64': (0x01000007, 3)}
    if arch not in baseline:
        raise ValueError(f'Unsupported macOS architecture: {arch}')
    cpu, subtype = baseline[arch]
    if len(header) != 32:
        raise ValueError('Truncated Mach-O header')
    magic, actual_cpu, actual_subtype, filetype = struct.unpack_from('<4I', header)
    if arch == 'x86_64':
        actual_subtype &= ~0x80000000
    if (magic, actual_cpu, actual_subtype, filetype) != (0xfeedfacf, cpu, subtype, 6):
        raise ValueError(f'The packaged Mach-O must be a thin, {arch} macOS dylib')
    otool = tools / 'llvm-otool'
    commands = command([otool, '-l', native]).stdout
    loads = set(re.findall(r'^\s*cmd (LC_\w+)$', commands, re.M))
    if not {'LC_CODE_SIGNATURE', 'LC_DYLD_CHAINED_FIXUPS', 'LC_BUILD_VERSION'} <= loads:
        raise ValueError('The Mach-O needs a signature, build platform and dyld chained fixups')
    if not re.search(r'^\s*platform (1|macos)\s*$', commands, re.M | re.I):
        raise ValueError('Mach-O payload was built for a platform other than macOS')
    if loads & {'LC_RPATH', 'LC_DYLD_ENVIRONMENT', 'LC_DYLD_INFO', 'LC_DYLD_INFO_ONLY'}:
        raise ValueError('Unsupported Mach-O search path, environment or legacy dyld relocation commands')
    if re.search(r'^\s*(nreloc|nextrel|nlocrel) [1-9]\d*\s*$', commands, re.M):
        raise ValueError('Mach-O payload contains unprocessed native relocations')
    fixups = command([otool, '-chained_fixups', native]).stdout
    if not re.search(r'fixups_version\s*= 0\b', fixups) or not re.search(r'symbols_format\s*= 0\b', fixups):
        raise ValueError('Unsupported dyld chained fixups version or symbol encoding')
    if not re.search(r'imports_format\s*= [123]\b', fixups):
        raise ValueError('Unsupported dyld chained import encoding')
    formats = sorted(set(map(int, re.findall(r'pointer_format\s*= (\d+)', fixups))))
    if set(formats) - {2, 6}:
        raise ValueError(f'Unsupported Mach-O chained pointer format: {formats}')
    names = library_names(native, tools, arch)
    if not names or names[0] != expected_id:
        raise ValueError(f'Unexpected Mach-O install name: {names[:1]}')
    unexpected = [name for name in names[1:] if name not in frameworks and not SYSTEM.fullmatch(name)]
    if unexpected:
        raise ValueError(f'Unplanned Mach-O dependencies: {unexpected}')
    exports = set(command([tools / 'llvm-nm', '-gUj', native]).stdout.splitlines())
    if exports != {'_' + name for name in EXPORTS}:
        raise ValueError(f'Mach-O exports differ from the binding ABI: {sorted(exports)}')
    return dict(architecture=arch, install_name=expected_id, dependencies=names[1:], chained_pointer_formats=formats)


def proxy_traits(obj, tools):
    # llvm-otool -s formats words according to alignment. Read the actual
    # bytes at the section's file offset to preserve their declaration order.
    headers = command([tools / 'llvm-otool', '-l', obj]).stdout
    for section in re.split(r'^Section\s*$', headers, flags=re.M)[1:]:
        fields = dict(re.findall(r'^\s*(sectname|segname|size|offset) (\S+)', section.split('Load command', 1)[0], re.M))
        if fields.get('sectname') == '__bqt_traits' and fields.get('segname') == '__DATA':
            size = int(fields['size'], 0)
            with obj.open('rb') as binary:
                binary.seek(int(fields['offset'], 0))
                values = binary.read(size)
            if len(values) != size:
                raise ValueError('Truncated Mach-O proxy trait section')
            return values
    return b''


@lru_cache(maxsize=None)
def deployment_target(qt, arch):
    core = qt / 'lib/QtCore.framework/QtCore'
    commands = command([llvm_bin() / 'llvm-otool', '-arch', arch, '-l', core]).stdout
    match = re.search(r'^\s*minos (\d+\.\d+(?:\.\d+)?)\s*$', commands, re.M)
    if not match:
        raise ValueError(f'Missing macOS deployment target in {core}')
    return '-mmacosx-version-min=' + match[1]


def compile_backend(source, qt, work, cxx, modules):
    from darwin_loader import embed
    from native_workspace import diagnostic_path
    target = host()
    arch = target.removeprefix('macos-')
    tools = llvm_bin()
    flags = compiler_flags(qt, cxx, modules)
    limit = int(os.environ.get('BQT_SHARD_OPERATIONS', '2048'))
    text = source.read_text()
    has_traits = ' bqt_proxy_traits[] =' in text
    sharded = use_shards(source, text, limit)
    del text
    depfile = work / 'wrappers.d'
    shards = None
    if sharded:
        from native_shards import compile_objects
        shards = compile_objects(source, work, flags, limit, combine=False)
        objects = [Path(name) for name in shards['object_files']]
        traits_object = work / 'shards/runtime.o'
    else:
        objects = [work / 'wrappers.o']
        traits_object = objects[0]
        log = diagnostic_path(work / 'native-compile.log')
        with log.open('w') as stream:
            result = subprocess.run([*flags, '-MD', '-MF', depfile, '-MT', 'wrappers.o',
                                     '-c', source, '-o', objects[0]], stdout=stream, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(f'Generated C++ compilation failed; see {log}')
    # A missing trait section is valid for profiles without any proxy classes.
    values = proxy_traits(traits_object, tools)
    traits = work / 'proxy-traits.bin'
    if has_traits != bool(values) or any(value not in (0, 1) for value in values):
        raise ValueError('Unexpected native proxy constructibility representation')
    if values:
        traits.write_bytes(values)
    else:
        traits.unlink(missing_ok=True)

    frameworks = qt_frameworks(qt, modules, tools, arch)
    binaries = [qt / 'lib' / name.removeprefix('@rpath/') for name in frameworks]
    exports = work / 'native.exports'
    exports.write_text(''.join('_' + name + '\n' for name in EXPORTS))
    native = work / 'native.dylib'
    identity = install_name(objects)
    apple_frameworks, metadata_files = sdk_frameworks(qt, frameworks)
    link_inputs = work / 'native-link-dependencies.bin'
    link = [cxx, *toolchain_flags(), deployment_target(qt, arch), '-dynamiclib', *objects,
            '-F' + str(qt / 'lib'), *binaries, *[flag for name in apple_frameworks for flag in ('-framework', name)],
            '-Xlinker', '-dependency_info', '-Xlinker', str(link_inputs), '-lffi', '-Wl,-undefined,error,-twolevel_namespace',
            '-Wl,-dead_strip,-dead_strip_dylibs,-fixup_chains', '-Wl,-install_name,' + identity,
            '-Xlinker', '-exported_symbols_list', '-Xlinker', str(exports), '-o', native]
    log = diagnostic_path(work / 'native-link.log')
    with log.open('w') as stream:
        result = subprocess.run(link, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'Mach-O binding linkage failed; see {log}')
    command(['xcrun', 'strip', '-x', native])
    command(['codesign', '--force', '--sign', '-', '--timestamp=none', native])
    command(['codesign', '--verify', '--strict', native])
    checked = validate(native, frameworks, tools, identity, arch)
    # Load every named dependency and the actual image with eager binding.
    # A fresh process prevents Qt from a previous generation satisfying imports.
    command([sys.executable, '-I', '-c',
             'import ctypes, os, sys\n'
             'frameworks = [ctypes.CDLL(p, mode=os.RTLD_NOW | os.RTLD_GLOBAL) for p in sys.argv[2:-1]]\n'
             'native = ctypes.CDLL(sys.argv[-1], mode=os.RTLD_NOW | os.RTLD_LOCAL)\n'
             'for name in sys.argv[1].split(): getattr(native, name)',
             ' '.join(EXPORTS), *binaries, native])
    undefined = sorted(command([tools / 'llvm-nm', '-uj', native]).stdout.splitlines())
    embedded, loader, payload = embed(native, frameworks, target)
    payload.update(checked)
    paths = [*shlex.split(depfile.read_text().replace('\\\n', ' ').partition(':')[2]), *binaries,
             *metadata_files, *linker_inputs(link_inputs), exports, native]
    dependencies = {}
    for path in dict.fromkeys(Path(path).absolute() for path in paths):
        with path.open('rb') as binary:
            dependencies[str(path)] = dict(resolved=str(path.resolve()),
                                           sha256=hashlib.file_digest(binary, 'sha256').hexdigest())
    stamp = work / 'native-macho-dependencies.json'
    stamp.write_text(json.dumps(dict(dependencies=dependencies), indent=2) + '\n')
    receipt = dict(platform=target, undefined_symbols=undefined,
                   compiler=command([cxx, '--version']).stdout.splitlines()[0],
                   exceptions=True, rtti=True, optimization='O1', compile_cache_hit=False,
                   proxy_constructibility=list(map(bool, values)) if values else None,
                   native_dependency_manifests=[str(stamp)], payload=payload)
    if sharded:
        receipt['shards'] = shards
    (work / 'backend.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return embedded, loader, receipt
