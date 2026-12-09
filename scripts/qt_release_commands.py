"""Commands for preparing the audited Qt runtime on a native build host."""
import os


def prepare_commands(python, qt, profile, release, target):
    sources = release / 'sources.json'
    notices = release / 'notices/notices.json'
    supplements = release / 'supplements.json'
    audit = release / 'asset-audit.json'
    assets = release / 'assets.json'
    manifest = release / 'runtime-release.json'
    common = ['--qt-root', qt]
    commands = [
        [python, 'generator/qt_sources.py', *common, '--output', sources],
        [python, 'generator/runtime_notices.py', *common, '--sources', sources,
         '--output', release / 'notices'],
        [python, 'generator/runtime_supplements.py', *common, '--sources', sources,
         '--notices', notices, '--output', supplements],
        [python, 'scripts/audit-qt-runtime-assets.py',
         *common, '--sources', sources, '--flavor', 'gpl', '--output', audit],
        [python, 'generator/runtime_assets.py', *common, '--profile', profile,
         '--sources', sources, '--audit', audit, '--output', assets],
        [python, 'scripts/prepare-qt-runtime-release.py', *common, '--profile', profile,
         '--sources', sources, '--notices', notices, '--supplements', supplements,
         '--assets', assets, '--target', target, '--output', manifest],
    ]
    if target.startswith('macos-'):
        commands.insert(0, [python, 'generator/qt_installer_evidence.py', *common,
                            '--archives', os.environ['BQT_QT_ARCHIVES']])
    return commands
