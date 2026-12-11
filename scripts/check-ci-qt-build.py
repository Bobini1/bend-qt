#!/usr/bin/env python3
"""Check that all reviewed CI targets preserve their native validation gates."""
import importlib.util
import json
from pathlib import Path
import re
import sys
from argparse import Namespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ci_build', ROOT / 'scripts/ci-qt-build.py')
ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)

spec = importlib.util.spec_from_file_location('qt612_checks', ROOT / 'scripts/check-qt612.py')
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)
PARTS = checks.PARTS
warning = ('warn: CPU lacks AVX support, strange crashes may occur. Reinstall Bun or use *-baseline build:\n'
           '  https://github.com/oven-sh/bun/releases/download/bun-v1.3.14/bun-darwin-x64-baseline.zip\n')
with (patch.object(checks.platform, 'system', return_value='Darwin'),
      patch.object(checks.platform, 'machine', return_value='x86_64'),
      patch.object(checks.subprocess, 'run') as sysctl):
    sysctl.return_value = Namespace(returncode=0, stdout='1\n')
    assert checks.rosetta_bun_warning(warning)
    assert not checks.rosetta_bun_warning(warning + 'compiler diagnostic\n')
    sysctl.return_value = Namespace(returncode=0, stdout='0\n')
    assert not checks.rosetta_bun_warning(warning)

# The workflow runs every part on its own runner, except regeneration: a second
# runner generates the same inputs, and the verdict compares both digests.
workflow = (ROOT / '.github/workflows/qt-builds.yml').read_text()
[matrix] = re.findall(r'^\s+part: \[([^\]]*)\]$', workflow, re.M)
assert [part.strip() for part in matrix.split(',')] == [p for p in PARTS if p != 'regeneration'], matrix
assert re.search(r'^\s+needs: \[check-612, regenerate-612\]$', workflow, re.M)
assert workflow.count('--role independent state') == 1 and workflow.count('--role tested state') == 1

for version in ci.TARGETS:
    config = ci.configuration(version)
    profile = ci.json.loads((config['profile'] / 'profile.json').read_text())
    assert profile['minimum_qt'] == version
    generated = list(map(str, ci.commands(config, 'generate')[0]))
    assert str(config['profile']) in generated and str(config['package']) in generated
    assert '--runtime-manifest' in generated
    for row in ci.commands(config, 'prepare'):
        assert Path(row[0]) == config['cache'] / 'venv/bin/python', (
            'Every release preparation stage needs the pinned REUSE environment', row)
    verified = [list(map(str, row)) for row in ci.commands(config, 'verify')]
    if version == ci.CANONICAL:
        assert len(verified) == 1
        assert {'--bundle', '--generator-checks', '--reject-system-qt'} <= set(verified[0])
        assert '--part' not in verified[0] and '--combine' not in verified[0]
        # Each part runs the same gate options; the verdict combines exactly them.
        for part in PARTS:
            [row] = [list(map(str, row)) for row in ci.commands(config, 'verify', [part])]
            assert row == verified[0] + ['--part', part]
        [row] = [list(map(str, row)) for row in ci.commands(config, 'verdict')]
        assert row[:len(verified[0])] == verified[0]
        assert row[len(verified[0]):] == ['--combine', '--independent-generation',
                                          str(ci.STATE / 'independent/generation.json')]
    else:
        assert any('scripts/check-qt-distribution-package.py' in row for row in verified)
        assert all(str(config['qt']) in row for row in verified)
        for stage, parts in (('verify', ['consumers']), ('verdict', [])):
            try:
                ci.commands(config, stage, parts)
            except ValueError:
                pass
            else:
                raise AssertionError('Only the canonical gate is checked in parts: ' + version)
    for stage in ('prepare', 'generate', 'verify') + (('verdict',) if version == ci.CANONICAL else ()):
        for row in ci.commands(config, stage):
            assert '--publish' not in row
try:
    ci.configuration('6.99.0')
except ValueError:
    pass
else:
    raise AssertionError('An unreviewed Qt version was accepted')
# Every target has its own package and runs a consumer on the matching CPU.
sys.path.insert(0, str(ROOT / 'generator'))
import package_target
import qt_targets
expected = {
    'linux-x86_64': ('ubuntu-24.04', 'linux', 'x86_64'),
    'linux-arm64': ('ubuntu-24.04-arm', 'linux', 'aarch64'),
    'macos-x86_64': ('macos-26-intel', 'darwin', 'x86_64'),
    'macos-arm64': ('macos-26', 'darwin', 'arm64'),
}
assert '    paths:' not in workflow
assert '    branches: [main]' in workflow and '  pull_request:' in workflow
matrix = re.findall(r'^ +[-] target: (\S+)\n +runner: (\S+)$', workflow, re.M)
assert sorted(matrix) == sorted((name, values[0]) for name, values in expected.items() if name != package_target.LINUX), matrix
assert set(expected) == set(package_target.TARGETS)
canonical = workflow.split('  generate-612:\n', 1)[1].split('  regenerate-612:\n', 1)[0]
assert 'runs-on: ' + expected[package_target.LINUX][0] in canonical
assert 'ci-qt-native-package.py --target "$TARGET"' in workflow
profile = ROOT / 'generator/qt612'
config = json.loads((profile / 'profile.json').read_text())
readme_template = profile / config['readme_template']
version = qt_targets.target(config['minimum_qt'])['package_version']
build_job = workflow.split('  native-612:', 1)[1].split('  clean-native-612:', 1)[0]
assert 'runs-on: ${{ matrix.build_runner || matrix.runner }}' in build_job
assert re.findall(r' *- target: (\S+)\n +runner: (\S+)\n +build_runner: (\S+)', build_job) == [
    ('macos-x86_64', 'macos-26-intel', 'macos-26')]
assert "'/usr/bin/arch -x86_64 /bin/bash -eo pipefail {0}'" in build_job
assert "architecture: ${{ matrix.target == 'macos-x86_64' && 'x64' || '' }}" in build_job
clean_job = workflow.split('  clean-native-612:', 1)[1].split('  generate-612:', 1)[0]
assert 'matrix: *native-targets' in clean_job and 'check-qt-target-bundle.py' in clean_job
assert 'runs-on: ${{ matrix.runner }}' in clean_job
assert '--runtime-only' in clean_job and 'setup-qt-target' not in clean_job
dirs, locks = set(), set()
for target, (_, system, machine) in expected.items():
    directory = 'qt612' if target == 'linux-x86_64' else 'qt612-' + target
    name = config['package_name'] if target == package_target.LINUX else f"{config['package_name']}-{target}"
    readme = package_target.render_readme(readme_template, target, f'{name}@{version}')
    assert f'`{name}@{version}`' in readme and not re.search(r'@[A-Z_]+@', readme)
    assert ('~/Library/Caches/bend-qt' if system == 'darwin' else '~/.cache/bend-qt') in readme
    if target == package_target.LINUX:
        assert readme == (ROOT / 'packages/qt612/README.md').read_text(), 'Regenerate the package README'
    args = Namespace(target=target, profile=profile, work=None, output=None, runtime_manifest=None,
                     extractor=None, qt_prefix=None, cxx=None)
    with patch.dict('os.environ', {'BQT_QT_ARCHIVES': '/kit/archives'}):
        commands = ci.prepare_commands('release-python', Path('/kit'), profile / 'profile.json', Path('/release'), target)
    assert all(row[0] == 'release-python' for row in commands)
    assert commands[-1][commands[-1].index('--target') + 1] == target
    assert ('qt_installer_evidence' in commands[0][1]) == package_target.is_macos(target)
    args.runtime_manifest = Path('/release/runtime-release.json')
    with patch.object(package_target.sys, 'platform', system), patch.object(package_target.platform, 'machine', return_value=machine):
        assert package_target.host() == target
        package_target.configure(args, ROOT, ROOT / 'build/toolchain')
        assert args.output == ROOT / 'packages' / directory and args.work == ROOT / 'build' / directory
        dirs.add(args.output)
        locks.add(package_target.name_lock(profile, target).path)
        for other in set(expected) - {target}:
            args.output = ROOT / 'packages' / package_target.directory('qt612', other)
            try:
                package_target.configure(args, ROOT, ROOT / 'build/toolchain')
            except ValueError as error:
                assert 'package directory' in str(error)
            else:
                raise AssertionError(f'{target} accepted {other}’s output directory')
assert len(dirs) == len(locks) == 4
print('PASS four native runner architectures, package isolation and canonical release gates')
