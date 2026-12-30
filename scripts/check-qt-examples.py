#!/usr/bin/env python3
"""Build the unmodified examples against the generated Linux package and exercise their windows."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROGRAMS = {
    'qt612/button': '',
    'qt612/greeting': 'Bend greeting',
    'gallery/main': 'Widget Gallery Qt 6.12.0',
    'filesystemexplorer/main': 'File System Explorer',
    'wearable/main': 'Wearable',
}


def launch(app, driver, title, env):
    with subprocess.Popen([app], cwd=app.parent, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True) as process:
        try:
            subprocess.run([driver, title], check=True, timeout=70)
            output, _ = process.communicate(timeout=20)
        except BaseException:
            process.kill()
            print(process.communicate()[0], flush=True)
            raise
        if (process.returncode or 'QT612_SHUTDOWN_OK owned=0' not in output or
                any(error in output for error in ('ReferenceError:', 'TypeError:', 'failed to load component'))):
            raise RuntimeError(f'{app} exited with {process.returncode}\n{output}')


def check():
    if '--display' not in sys.argv:
        # The driver may only interact with windows on its own X server.
        subprocess.run(['xvfb-run', '-a', '-s', '-screen 0 1280x1024x24',
                        sys.executable, __file__, '--display'], check=True)
        return
    with tempfile.TemporaryDirectory(prefix='qt-examples-') as tmp:
        work = Path(tmp)
        driver = work / 'window'
        subprocess.run(['cc', ROOT / 'scripts/fixtures/example-window.c', '-lX11', '-o', driver], check=True)
        (work / 'packages').symlink_to(ROOT / 'packages', target_is_directory=True)
        shutil.copytree(ROOT / 'examples', work / 'examples', ignore=shutil.ignore_patterns('app', '*-app'))
        env = dict(os.environ, HOME=tmp, BEND_QT_CACHE_DIR=tmp, QT_QPA_PLATFORM='xcb',
                   QT_QUICK_BACKEND='software', BEND_QT_CHECK_SHUTDOWN='1')
        for key in ('BEND_QT_RUNTIME', 'BEND_QT_LIBRARY', 'LD_LIBRARY_PATH', 'QT_PLUGIN_PATH',
                    'QT_QPA_PLATFORM_PLUGIN_PATH', 'QML_IMPORT_PATH', 'QML2_IMPORT_PATH'):
            env.pop(key, None)
        for name, title in PROGRAMS.items():
            source = (work / 'examples' / name).with_suffix('.bend')
            # Keep each binary next to its QML, as in the documented build.
            app = source.with_suffix('.app')
            subprocess.run([Path.home() / '.bend/bin/bend', source.name, '-o', app],
                           cwd=source.parent, check=True, timeout=900)
            launch(app, driver, title, env)
            app.unlink()
            print('PASS', name, flush=True)


if __name__ == '__main__':
    check()
