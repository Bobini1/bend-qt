"""Probe the enclosing framework and originally signed nested helper on real macOS."""
import hashlib
from pathlib import Path
import subprocess
import sys
import py7zr
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'generator'))
from package_target import host
from runtime_layout import is_native_magic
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
binaries = set()
for n, p in files.items():
    with p.open('rb') as fp:
        if is_native_magic(fp.read(4)): binaries.add(n)
target = host()
receipt = macos_deployment.stage(qt, workdir / 'signed', files, original, binaries, target)
root, omitted, changed = macos_deployment.verify(qt, receipt, files, original, binaries, target)
assert omitted and changed
deployed = root / framework.relative_to(qt)
helper, = deployed.rglob('QtWebEngineProcess.app')
binary = helper / 'Contents/MacOS/QtWebEngineProcess'
with macos_deployment._image(qt / binary.relative_to(root), target) as image:
    assert digest(binary) == hashlib.sha256(image).hexdigest()
assert binary.stat().st_size < (qt / binary.relative_to(root)).stat().st_size
for signed in (helper, deployed):
    subprocess.run(['/usr/bin/codesign', '--verify', '--strict', '--deep', '--all-architectures', '--verbose=2', signed], check=True)
print('Verified original nested QtWebEngineProcess in the header-free signed enclosing framework.')
