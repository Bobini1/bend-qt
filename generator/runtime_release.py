"""Validate reviewable source/notice inputs before packaging a Qt runtime.

A release manifest cannot authorize an unknown Qt binary with a boolean flag.
Installer binaries are rechecked against their actual SPDX inventory, omitted
files need explicit byte-pinned evidence, and matching source artifacts must
exist before package generation starts.
"""
import hashlib
import itertools
import json
from pathlib import Path
from urllib.parse import urlparse

import output_files
from package_target import LINUX, is_macos
from portable_paths import portable, require_portable
from qt_licenses import Inventory, allows
from qt_targets import installed_version
from runtime_bundle import embed, framework_links, relative_path
from runtime_deployment import loader
from runtime_layout import framework_files, is_framework_header, is_native_magic, target_for_kit
from runtime_selection import select


def checked_file(row, base):
    path = Path(row['file'])
    if not path.is_absolute():
        path = base / path
    if not path.is_file() or not path.stat().st_size:
        raise ValueError('Missing release input: ' + str(path))
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != row['sha256']:
        raise ValueError('Release input changed: ' + str(path))
    return path.resolve()


def checked_source(row, base):
    url = urlparse(row.get('url', ''))
    if url.scheme != 'https' or not url.netloc:
        raise ValueError('A corresponding-source artifact needs an HTTPS distribution URL')
    result = dict(row, file=str(checked_file(row, base)))
    result['overlays'] = []
    for overlay in row.get('overlays', []):
        relative_path(overlay['path'])
        result['overlays'].append(checked_source(overlay, base))
    result['submodules'] = {}
    for name, child in row.get('submodules', {}).items():
        relative_path(name)
        result['submodules'][name] = checked_source(child, base)
    return result


def deploy_macos_runtime(qt, manifest, data, files, expected, stage_directory, binaries, target):
    from macos_deployment import stage, verify
    original = {name: qt / name for name in binaries}
    roots = set()
    for name in files:
        parts = Path(name).parts
        if len(parts) > 2 and parts[0] == 'lib' and parts[1].endswith('.framework'):
            original[name] = qt / name
            roots.add(parts[:2])
    if any(is_framework_header(name) for name in original):
        raise ValueError('Runtime frameworks must exclude the Qt SDK Headers tree')
    headers = {name: row for name, row in data['excluded_assets'].items()
               if is_framework_header(name) and Path(name).parts[:2] in roots}
    original.update({name: qt / name for name in headers})
    checksums = {name: headers[name]['sha256'] if name in headers else expected[name] for name in original}
    if stage_directory is not None:
        receipt = stage(qt, stage_directory, original, checksums, binaries, target)
        with receipt.open('rb') as stream:
            data['framework_deployment'] = dict(file=str(receipt.relative_to(manifest.parent)),
                sha256=hashlib.file_digest(stream, 'sha256').hexdigest())
    if 'framework_deployment' not in data:
        raise ValueError('A macOS release needs a verified signed framework deployment')
    receipt = checked_file(data['framework_deployment'], manifest.parent)
    root, omitted, changed = verify(qt, receipt, original, checksums, binaries, target)
    if omitted != headers.keys() or not changed.keys() <= files.keys():
        raise ValueError('The signed deployment differs from the audited runtime file plan')
    expected.update(changed)
    files.update({name: root / name for name in original if name not in omitted})
    if stage_directory is not None:
        manifest.write_text(json.dumps(data, indent=2) + '\n')
    return root


def prepare(manifest, qt, profile, *, target=None, stage_directory=None):
    qt = Path(qt).resolve()
    manifest = Path(manifest).resolve(); base = manifest.parent
    data = json.loads(manifest.read_text())
    version = installed_version(qt); flavor = profile['license_flavor']
    target = target_for_kit(qt, target)
    if (data.get('schema') != 1 or data.get('qt') != version
            or data.get('flavor') != flavor or profile['minimum_qt'] != version
            or data.get('target', LINUX) != target):
        raise ValueError('The runtime release manifest does not match the Qt target/flavor')
    inventory = Inventory(qt)
    inventory.require(profile['qt_modules'], flavor)
    if not data.get('package_license'):
        raise ValueError('A release needs an explicit component-aware package LICENSE; the Hub default cannot license embedded Qt')
    package_license = checked_file(data['package_license'], base)
    legal, source_rows, delivered_sources = {}, data.get('sources', {}), {}
    for source, row in source_rows.items():
        # Source delivery is separate from consumer installation. Archives are
        # prepared here for the release and get public download locations in
        # the embedded source manifest; no consumer download is performed.
        delivered_sources[source] = checked_source(row, base)
    for name, row in data.get('notices', {}).items():
        relative_path(name)
        if not name.startswith('notices/'):
            raise ValueError('License notices belong under notices/: ' + name)
        legal[name] = checked_file(row, base)
    if not legal:
        raise ValueError('A runtime release needs component license/copyright notices')
    supplements = data.get('supplements', {})
    for name, row in supplements.items():
        relative_path(name)
        row = dict(row)
        # Runtime selection verifies these bytes too. Resolve notice paths
        # once so they work independently of the maintainer's current cwd.
        row['notices'] = [dict(item, file=str(checked_file(item, base))) for item in row.get('notices', [])]
        supplements[name] = row
    selection = select(qt, flavor, supplements=supplements, target=target)
    if not selection['binary_selection_complete']:
        raise ValueError('The runtime release has missing binary license/dependency evidence: '
                         + ', '.join(row['path'] for row in selection['unknown'])
                         + '; unresolved=' + str(len(selection['unresolved_dependencies'])))
    files = {name: Path(qt) / name for name in selection['files']}
    for name, row in data.get('assets', {}).items():
        relative_path(name)
        if name in files or name in selection['aliases'] or name in legal:
            raise ValueError('A release asset shadows another runtime file: ' + name)
        source = checked_file(row, base)
        if allows(row['expression'], flavor) is not True:
            raise ValueError('No permitted asset license: ' + name)
        if not row.get('source') or not row.get('notices'):
            raise ValueError('A release asset needs source and notice evidence: ' + name)
        # A plugin or helper cannot bypass the binary audit by being called data.
        with source.open('rb') as stream:
            magic = stream.read(4)
            if is_native_magic(magic):
                kind = 'ELF' if magic == b'\x7fELF' else 'Mach-O'
                raise ValueError(f'The {kind} runtime belongs in the audited binary inventory: {name}')
        files[name] = source
    all_rows = [*selection['files'].values(), *data.get('assets', {}).values()]
    for row in all_rows:
        sources = list(dict.fromkeys([*row.get('sources', []), *([row['source']] if row.get('source') else [
            root['downloadLocation'] for root in row.get('repositories', [])])]))
        if not sources or any(source not in delivered_sources for source in sources):
            raise ValueError('Missing matching corresponding source for ' + row.get('path', 'runtime asset') + ': ' + str(sources))
        notices = row.get('notices', [])
        # SPDX binary rows are connected to their component notice set by
        # source repository; supplemental/data rows name theirs explicitly.
        if not notices:
            notices = [name for source in sources for name in source_rows[source].get('notices', [])]
        for notice in notices:
            if isinstance(notice, dict):
                checked_file(notice, base)
            elif notice not in legal:
                raise ValueError('Missing component notice: ' + notice)
        if not notices:
            raise ValueError('Missing component license/copyright notice for ' + str(sources))
    # Check every installed runtime data file rather than assuming that the
    # nearest library's license covers QML, shaders, images and WebEngine data.
    omitted = []
    excluded = {row['path'] for row in selection['excluded']}
    standalone = (path for top in ('qml', 'resources', 'translations')
                  for path in (Path(qt) / top).rglob('*'))
    for path in itertools.chain(standalone, (p for p in framework_files(qt) if not p.is_symlink())):
        if not path.is_file():
            continue
        name = path.relative_to(qt).as_posix()
        if name not in files and name not in selection['aliases'] and name not in excluded:
            omitted.append(name)
    reviewed_exclusions = data.get('excluded_assets', {})
    for name in omitted:
        row = reviewed_exclusions.get(name)
        if not row or not row.get('reason'):
            raise ValueError('Unclassified installed runtime asset: ' + name)
        checked_file(dict(row, file=str(Path(qt) / name)), base)
    files.update(legal)
    # Preserve the original SPDX documents and their full third-party license
    # text, not just our chosen top-level module expression.
    for path in inventory.documents:
        files['notices/sbom/' + Path(path).name] = Path(path)
    expected = {name: row['sha256'] for name, row in selection['files'].items()}
    expected.update({name: row['sha256'] for name, row in data.get('assets', {}).items()})
    expected.update({name: row['sha256'] for name, row in data.get('notices', {}).items()})
    expected.update({'notices/sbom/' + Path(path).name: digest for path, digest in inventory.evidence.items()})
    expected['notices/DISTRIBUTION-LICENSE'] = data['package_license']['sha256']
    framework_root = None
    if is_macos(target):
        framework_root = deploy_macos_runtime(qt, manifest, data, files, expected, stage_directory,
                                              set(selection['files']), target)
        for name, (value, _) in framework_links(framework_root, files).items():
            expected[name] = hashlib.sha256(value.encode()).hexdigest()
    raw = manifest.read_bytes()
    # The manifest file locates each pinned input on this machine. The package
    # identifies the release by what remains: every input's digest, source,
    # license and notice, which is the same on every machine.
    release = portable(public_value(json.loads(raw)), qt)
    return dict(qt=Path(qt), files=files, framework_root=framework_root, aliases=selection['aliases'], selection=selection,
                expected_sha256=expected, package_license=package_license,
                sources=delivered_sources, manifest=data,
                manifest_sha256=hashlib.sha256(raw).hexdigest(),
                release_sha256=hashlib.sha256(json.dumps(release, sort_keys=True).encode()).hexdigest())


def public_value(value):
    """Drops the local file locations of byte-pinned inputs; their digests remain."""
    if isinstance(value, dict):
        return {key: public_value(item) for key, item in value.items() if key != 'file'}
    if isinstance(value, list):
        return [public_value(item) for item in value]
    return value


def package(prepared, profile, work, *, owners=None, include_loader=True):
    work = Path(work); work.mkdir(parents=True, exist_ok=True)
    source_manifest = work / 'runtime-sources.json'
    # Local build paths do not belong in the distributed source manifest.
    public = portable(public_value(prepared['sources']), prepared['qt'])
    source_manifest.write_text(json.dumps(public, indent=2) + '\n')
    files = dict(prepared['files'], **{'notices/corresponding-sources.json': source_manifest})
    files['notices/DISTRIBUTION-LICENSE'] = prepared['package_license']
    # The release writes these notices. Upstream notices and SBOMs may name
    # Qt's own build directories, which are the same for every maintainer.
    for name in ('notices/BUILDING.txt', 'notices/DISTRIBUTION-LICENSE'):
        if name in files:
            require_portable(Path(files[name]).read_text(), prepared['qt'], name)
    if owners is not None:
        owners = {name: owners.get(name, {'base'}) for name in files}
    target = prepared['selection']['target']
    bundle = embed(files, aliases=prepared['aliases'], target=target,
        framework_root=prepared['framework_root'], context=dict(
        qt=profile['minimum_qt'], flavor=profile['license_flavor'],
        target=target, release_sha256=prepared['release_sha256']), owners=owners)
    for row in bundle['manifest']['files']:
        expected = prepared['expected_sha256'].get(row['path'])
        if expected and row['sha256'] != expected:
            raise ValueError('A runtime release file changed during native compilation: ' + row['path'])
    for name, value in bundle['manifest'].get('symlinks', {}).items():
        if hashlib.sha256(value.encode()).hexdigest() != prepared['expected_sha256'].get(name):
            raise ValueError('A runtime framework link changed during native compilation: ' + name)
    if include_loader:
        bundle['c'] += loader(prepared['selection'], profile['qt_modules'])
        bundle['c'] = '#define BQT_BUNDLED_RUNTIME 1\n' + bundle['c']
    bundle['notice_files'] = {name: path for name, path in files.items() if name.startswith('notices/')}
    return bundle


def write_notices(bundle, output):
    """Include the embedded notices as readable files in release archives."""
    output = Path(output).resolve()
    hashes = {}
    for row in bundle['manifest']['files']:
        name = row['path']
        if not name.startswith('notices/'):
            continue
        path = output / relative_path(name)
        if path.resolve() != path:
            raise ValueError('Unexpected symlink in package notice path: ' + name)
        data = Path(bundle['notice_files'][name]).read_bytes()
        if hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError('Notice differs from the bundled runtime: ' + name)
        path.parent.mkdir(parents=True, exist_ok=True)
        output_files.write_bytes(path, data)
        hashes[name] = row['sha256']
    return hashes
