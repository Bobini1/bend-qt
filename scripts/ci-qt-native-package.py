#!/usr/bin/env python3
"""Build a complete bundled Qt package and test it through a fresh BendHub import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'generator'))
import package_target
from qt_release_commands import prepare_commands


def archive_verified_package(work, package, profile, target):
    generation_file = work / 'generation/generation.json'
    receipt_file = work / 'checks/receipt.json'
    generation = json.loads(generation_file.read_text())
    receipt = json.loads(receipt_file.read_text())
    configured = json.loads((profile / 'profile.json').read_text())
    expected_parts = ['base', *(group['name'] for group in configured['native_modules'])]
    if (generation['qt'] != configured['minimum_qt'] or generation['native_modules'] != expected_parts
            or generation['profile']['qt_modules'] != configured['qt_modules']):
        raise ValueError('The generated package does not cover the configured Qt profile')
    if (generation['target'] != target or receipt['consumer_target'] != target
            or receipt['verification_complete'] is not True):
        raise ValueError(f'Cannot archive {target} without matching generation and consumer receipts')
    readme_hash = hashlib.sha256((ROOT / 'packages/README.md').read_bytes()).hexdigest()
    if generation['generated_sha256'].get('README.md') != readme_hash:
        raise ValueError(f'Cannot archive {target} without the canonical package README')
    release = json.loads((work / 'release/runtime-release.receipt.json').read_text())
    if (generation['runtime_manifest_sha256'] != release['manifest_sha256']
            or release['verification_complete'] is not True
            or not any(run['qt_root'] == 'None' for run in receipt['runs'])):
        raise ValueError(f'Cannot archive {target} without a verified bundled runtime and default launch')
    archive = work / 'package.tar.gz'
    temporary = archive.with_suffix('.tmp')
    try:
        with tarfile.open(temporary, 'w:gz', compresslevel=1) as output:
            for name, expected in sorted(generation['generated_sha256'].items()):
                source = package / name
                with source.open('rb') as binary:
                    if hashlib.file_digest(binary, 'sha256').hexdigest() != expected:
                        raise ValueError('Package differs from the generation receipt: ' + name)
                output.add(source, arcname=f'{package.name}/{name}')
            output.add(generation_file, arcname='generation.json')
            output.add(receipt_file, arcname='receipt.json')
            output.add(work / 'release/runtime-release.receipt.json', arcname='runtime-release.receipt.json')
            output.add(profile / target / 'names.lock.json', arcname='names.lock.json')
            output.add(work / 'checks/consumer/target-callbacks', arcname='consumer/target-callbacks')
        temporary.replace(archive)
    finally:
        temporary.unlink(missing_ok=True)
    print(f'Archived the verified native package at {archive}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True, choices=tuple(t for t in package_target.TARGETS if t != package_target.LINUX))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    if args.target != package_target.host():
        parser.error(f'{args.target} requires a matching native runner')
    work = args.work.resolve()
    profile = ROOT / 'generator/qt612'
    package = work / package_target.directory(profile.name, args.target)
    qt = Path(os.environ['BQT_QT_PREFIX'])
    release = work / 'release'
    python = os.environ['BQT_RELEASE_PYTHON']
    commands = prepare_commands(python, qt, profile / 'profile.json', release, args.target)
    if package_target.is_macos(args.target):
        commands.insert(0, [sys.executable, 'scripts/check-qt-macho.py', '--frameworks', qt,
                            '--profile', profile / 'profile.json'])
    commands.append([python, 'generator/generate.py', '--profile', profile, '--target', args.target,
                     '--qt-prefix', qt, '--extractor', os.environ['BQT_EXTRACTOR'],
                     '--pyside-source', os.environ['BQT_PYSIDE_SOURCE'], '--work', work / 'generation',
                     '--runtime-manifest', release / 'runtime-release.json', '--output', package])
    commands.append([sys.executable, 'scripts/check-qt-distribution-package.py', '--api-only',
                     '--package', package, '--qt-root', qt, '--work', work / 'checks'])
    if package_target.is_macos(args.target):
        # Exercise the loader rules on an actual partition of this generation.
        commands.append([sys.executable, 'scripts/check-qt-macho.py', '--work',
                         work / 'generation/modules/NetworkAuth'])
    else:
        commands.append([sys.executable, 'scripts/check-qt612-backend.py', '--qt-root', qt,
                         '--work', work / 'elf-controls'])
    commands.append([sys.executable, 'scripts/check-qt-callbacks.py', '--runtime-only', '--package', package,
                     '--work', work / 'checks', '--qt-root', qt, '--only', 'target-callbacks', '--skip-examples'])
    for command in commands:
        print(shlex.join(map(str, command)), flush=True)
        subprocess.run(command, cwd=ROOT, check=True)
    archive_verified_package(work, package, profile, args.target)


if __name__ == '__main__':
    main()
