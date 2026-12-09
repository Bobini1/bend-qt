"""Probe the enclosing framework and originally signed nested helper on real macOS."""
import hashlib
from pathlib import Path
import subprocess
import sys
import py7zr
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'generator'))
import macos_deployment

archive, workdir = map(Path, sys.argv[1:])
kit = workdir / 'installer'
with py7zr.SevenZipFile(archive) as source:
    source.extractall(path=kit)
framework, = kit.rglob('QtWebEngineCore.framework')
qt = framework.parent.parent
files = {p.relative_to(qt).as_posix(): p for p in framework.rglob('*') if p.is_file() and not p.is_symlink()}
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
original = {name: digest(path) for name, path in files.items()}
receipt = macos_deployment.stage(qt, workdir / 'signed', files, original)
root, omitted, changed = macos_deployment.verify(qt, receipt, files, original)
assert omitted and changed
deployed = root / framework.relative_to(qt)
helper, = deployed.rglob('QtWebEngineProcess.app')
binary = helper / 'Contents/MacOS/QtWebEngineProcess'
assert digest(binary) == original[binary.relative_to(root).as_posix()]
for signed in (helper, deployed):
    subprocess.run(['/usr/bin/codesign', '--verify', '--strict', '--deep', '--all-architectures', '--verbose=2', signed], check=True)
print('Verified original nested QtWebEngineProcess in the header-free signed enclosing framework.')
