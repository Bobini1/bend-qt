#!/usr/bin/env python3
"""Run the transferred Hub consumer on a fresh native runner without its build kit."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'generator'))
import package_target
from runtime_layout import is_native_magic

PROGRAM = 'target-callbacks'
FIXTURE = ROOT / 'scripts/fixtures' / (PROGRAM + '.bend')
MARKER = 'QT612_TARGET_CALLBACKS_OK native_signal=1 qml_constructor=1 qml_extension=1'


def sha256(path):
    with path.open('rb') as binary:
        return hashlib.file_digest(binary, 'sha256').hexdigest()


def verify_build(receipt, executable, target):
    digest = sha256(executable)
    if (receipt['verification_complete'] is not True or receipt['consumer_target'] != target
            or receipt['fixture_sha256'][PROGRAM] != sha256(FIXTURE)):
        raise ValueError('The build receipt does not match this target and fixture')
    [build] = receipt['builds']
    if (build['programs'] != [PROGRAM] or build['validated'] is not True
            or not build['fresh_hub_cache'] or build['architecture'] != platform.machine()
            or build['executable_sha256'] != digest):
        raise ValueError('The transferred executable does not match the fresh native Hub build')
    required = {'qt.bend', 'qt.c', 'manifest', *receipt['required_hub_files']}
    fetches = set(receipt['fetches'])
    if any(f"/{receipt['package']}/{name}" not in fetches for name in required):
        raise ValueError('The build receipt is missing required Hub fetches')
    roots = {r['qt_root'] for r in receipt['runs'] if r['program'] == PROGRAM and r['marker'] == MARKER}
    if 'None' not in roots or len(roots) < 2:
        raise ValueError('Missing a bundled or replacement Qt run on the build runner')
    for prefix in roots - {'None'}:
        if Path(prefix).exists():
            raise ValueError('The build kit is still present on the consumer runner: ' + prefix)
    return digest


def loaded_qt_images(trace, cache, macos):
    # dyld prints a UUID and absolute path. glibc's "calling init" reports
    # actual loaded objects, whereas "trying file" also includes failed probes.
    pattern = (r'^dyld(?:\[\d+\])?:\s*.*?\s(/.+)$' if macos else
               r'^\s*\d+:\s*calling init:\s*(/.+)$')
    paths = {Path(p.strip()) for p in re.findall(pattern, trace, re.M)}
    bundle = cache.resolve()
    images, modules = set(), set()
    for path in paths:
        module = re.fullmatch(r'libQt[56](\w+)\.so(?:\..*)?', path.name)
        framework = re.search(r'/(Qt\w+)\.framework/', str(path))
        plugin = ('plugins' in path.parts or 'qml' in path.parts or 'qoffscreen' in path.name)
        if not (module or framework or plugin):
            continue
        if not path.resolve().is_relative_to(bundle):
            raise ValueError(f'Qt loaded an image from outside the fresh cache: {path}')
        images.add(str(path.resolve().relative_to(bundle)))
        if module:
            modules.add(module[1])
        if framework:
            modules.add(framework[1][2:])
    missing = {'Core', 'Gui', 'Qml', 'Widgets'} - modules
    if missing or not any('qoffscreen' in name for name in images):
        raise ValueError(f'Incomplete Qt loader trace. Missing modules {sorted(missing)} or offscreen platform plugin')
    return sorted(images)


def qml_import(trace, cache):
    module = re.search(r"QtQml\.Models module's qmldir found at \"([^\"]+)\"", trace)
    if not module:
        raise ValueError('Qt did not locate the QtQml.Models import in the bundle')
    if module[1].startswith(':/'):
        return module[1]  # Compiled-in QML resources follow their loaded Qt image.
    qmldir = Path(module[1]).resolve(strict=True)
    return str(qmldir.relative_to(cache.resolve()))


def verify_thin_images(cache, target):
    cpu = {package_target.MAC: 0x0100000c, package_target.MAC_X64: 0x01000007}[target]
    expected = struct.pack('<2I', 0xfeedfacf, cpu)
    count = 0
    for path in cache.rglob('*'):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open('rb') as binary:
            header = binary.read(8)
        if is_native_magic(header):
            if header != expected:
                raise ValueError(f'Expected a thin {target} runtime image: {path}')
            count += 1
    if not count:
        raise ValueError('No Mach-O images in the consumer cache')
    return count


def verify_frameworks(cache):
    frameworks = sorted(cache.rglob('*.framework'))
    if not any(path.name == 'QtCore.framework' for path in frameworks):
        raise ValueError('QtCore.framework is missing from the extracted runtime')
    for path in frameworks:
        headers = next(path.rglob('Headers'), None)
        if headers is not None:
            raise ValueError(f'The runtime includes a framework SDK header directory: {headers}')
        subprocess.run(['/usr/bin/codesign', '--verify', '--strict', path], check=True, timeout=60)
    return [str(path.relative_to(cache)) for path in frameworks]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--executable', type=Path, required=True)
    parser.add_argument('--build-receipt', type=Path, required=True)
    parser.add_argument('--target', choices=package_target.TARGETS, required=True)
    parser.add_argument('--output', type=Path, required=True, help='Consumer verification receipt')
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.unlink(missing_ok=True)
    if args.target != package_target.host():
        parser.error('Run the consumer on its native target')
    receipt = json.loads(args.build_receipt.read_text())
    executable = args.executable.resolve(strict=True)
    digest = verify_build(receipt, executable, args.target)
    macos = package_target.is_macos(args.target)
    with tempfile.TemporaryDirectory(prefix='bend-qt-clean-consumer-') as tmp:
        home = Path(tmp).resolve()
        cache = home / 'cache'
        cache.mkdir()
        # The native executable is the only program needed here. Start with
        # empty caches and no inherited SDK, Qt, QML or linker search paths.
        env = dict(PATH='/usr/bin:/bin', HOME=str(home), TMPDIR=str(home),
                   XDG_CACHE_HOME=str(cache), XDG_RUNTIME_DIR=str(home),
                   LANG='en_US.UTF-8' if macos else 'C.UTF-8',
                   QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software', QML_IMPORT_TRACE='1',
                   BEND_QT_CHECK_SHUTDOWN='1')
        env['DYLD_PRINT_LIBRARIES' if macos else 'LD_DEBUG'] = '1' if macos else 'libs'
        result = subprocess.run([executable, '+RTS', '--threads', '2'], cwd=home, env=env,
                                text=True, capture_output=True, timeout=300)
        log = args.output.with_suffix('.log')
        log.write_text(result.stdout + result.stderr)
        if result.returncode or not {MARKER, 'QT612_SHUTDOWN_OK owned=0'} <= set(result.stdout.splitlines()):
            raise RuntimeError(f'Transferred consumer failed ({result.returncode}); see {log}')
        images = loaded_qt_images(result.stderr, cache / 'bend-qt', macos)
        qmldir = qml_import(result.stderr, cache / 'bend-qt')
        clean = dict(verification_complete=True, target=args.target, package=receipt['package'],
                     executable_sha256=digest, loaded_qt_images=images, empty_cache=True,
                     qml_import=qmldir, marker=MARKER)
        if macos:
            clean['verified_thin_images'] = verify_thin_images(cache / 'bend-qt', args.target)
            clean['verified_framework_signatures'] = verify_frameworks(cache / 'bend-qt')
    args.output.write_text(json.dumps(clean, indent=2) + '\n')
    print(f'PASS {args.target}: the Hub consumer ran using {len(images)} bundled Qt images')


if __name__ == '__main__':
    main()
