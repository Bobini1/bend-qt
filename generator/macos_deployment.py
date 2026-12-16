"""Deploy one architecture of the audited Qt runtime, without framework SDK headers."""
from contextlib import contextmanager
import errno
import hashlib
import json
import mmap
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from package_target import MAC, MAC_X64
from runtime_layout import is_framework_header


def _digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@contextmanager
def _image(path, target, *, require_thin=False):
    """Expose exactly one 64-bit Mach-O image from Qt's thin or universal file."""
    wanted = {MAC: 0x0100000c, MAC_X64: 0x01000007}[target]
    with path.open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        offset, size = 0, len(raw)
        if raw[:4] == b'\xca\xfe\xba\xbe':
            if require_thin:
                raise ValueError(f'The deployed runtime still contains a universal binary: {path}')
            count, = struct.unpack_from('>I', raw, 4)
            end = 8 + count * 20
            if end > len(raw):
                raise ValueError(f'Invalid universal Qt binary header: {path}')
            ranges, cpus = [], set()
            for index in range(count):
                cpu, subtype, start, length, align = struct.unpack_from('>5I', raw, 8 + 20 * index)
                if (cpu in cpus or length < 32 or align > 30 or start < end or start + length > len(raw)
                        or start % (1 << align) or any(start < high and low < start + length for low, high in ranges)
                        or struct.unpack_from('<3I', raw, start) != (0xfeedfacf, cpu, subtype)):
                    raise ValueError(f'Invalid universal Qt binary slice: {path}')
                cpus.add(cpu)
                ranges.append((start, start + length))
                if cpu == wanted:
                    offset, size = start, length
            if wanted not in cpus:
                raise ValueError(f'Missing {target} slice in {path}')
        if size < 32 or struct.unpack_from('<2I', raw, offset) != (0xfeedfacf, wanted):
            raise ValueError(f'Expected a {target} Mach-O image: {path}')
        with memoryview(raw)[offset:offset + size] as image:
            yield image


def _copy_image(source, deployed, target):
    deployed.parent.mkdir(parents=True, exist_ok=True)
    with _image(source, target) as image, deployed.open('wb') as output:
        output.write(image)
    shutil.copymode(source, deployed)


def _unsigned_digest(image, path):
    """Fingerprint the selected machine code and load commands, allowing re-signing."""
    commands, load_size = struct.unpack_from('<2I', image, 16)
    if 32 + load_size > len(image):
        raise ValueError(f'Invalid Qt Mach-O slice header: {path}')
    header = bytearray(image[:32 + load_size])
    position = 32
    signature = linkedit = None
    for _ in range(commands):
        command, length = struct.unpack_from('<2I', header, position)
        if length < 8 or position + length > len(header):
            raise ValueError(f'Invalid Mach-O load command: {path}')
        if command == 0x1d:  # LC_CODE_SIGNATURE
            signature, sig_size = struct.unpack_from('<2I', header, position + 8)
            if signature + sig_size != len(image) or sig_size == 0:
                raise ValueError(f'Unexpected Qt code signature extent: {path}')
            struct.pack_into('<I', header, position + 12, 0)
        if command == 0x19 and header[position + 8:position + 24].rstrip(b'\0') == b'__LINKEDIT':
            vm_size, linkedit, file_size = struct.unpack_from('<3Q', header, position + 32)
            if linkedit + file_size != len(image) or not file_size <= vm_size < file_size + 0x4000:
                raise ValueError(f'Unexpected Qt __LINKEDIT extent: {path}')
            struct.pack_into('<Q', header, position + 32, 0)
            struct.pack_into('<Q', header, position + 48, 0)
        position += length
    if (position != len(header) or linkedit is None or signature is None
            or not len(header) <= linkedit <= signature):
        raise ValueError(f'Expected a signed Qt Mach-O image: {path}')
    digest = hashlib.sha256(header)
    with image[len(header):signature] as body:
        digest.update(body)
    return digest.digest()


def _verify_image(original, deployed, target, installer_hash, *, resigned=False):
    with _image(original, target) as source, _image(deployed, target, require_thin=True) as result:
        original_slice = hashlib.sha256(source).hexdigest()
        deployed_hash = hashlib.sha256(result).hexdigest()
        if original_slice != deployed_hash:
            if not resigned:
                raise ValueError(f'Deployed runtime differs from its signed installer slice: {deployed}')
            if _unsigned_digest(source, original) != _unsigned_digest(result, deployed):
                raise ValueError(f'Framework signing changed the Qt machine code or load commands: {deployed}')
    return dict(installer_sha256=installer_hash, installer_slice_sha256=original_slice, sha256=deployed_hash)


def _inventory(framework, root):
    files, links = set(), {}
    for path in framework.rglob('*'):
        name = path.relative_to(root).as_posix()
        if path.is_symlink():
            link = os.readlink(path)
            if os.path.isabs(link) or not path.resolve(strict=True).is_relative_to(framework):
                raise ValueError('Qt framework link leaves the bundle: ' + name)
            links[name] = link
        elif path.is_file():
            files.add(name)
    return files, links


def _sdk_link(name):
    parts = Path(name).parts
    return (len(parts) == 3 and parts[2] == 'Headers') or is_framework_header(name)


def _frameworks(files):
    roots = set()
    for name in files:
        p = Path(name)
        if len(p.parts) >= 5 and p.parts[0] == 'lib' and p.parts[1].endswith('.framework'):
            roots.add(Path(*p.parts[:2]))
    if not roots:
        raise ValueError('No signed Qt frameworks in the deployment inventory')
    return sorted(roots)


def _inspect(qt, destination, files, expected, binaries, target, *, signing):
    omitted, changed = {}, {}
    standalone = set(binaries)
    for name in _frameworks(files):
        original, deployed = qt / name, destination / name
        before, links = _inventory(original, qt)
        prefix = name.as_posix() + '/'
        audited = {n for n in files if n.startswith(prefix)}
        if before != audited:
            raise ValueError(f'Framework inventory differs from the audited installer: {name}: {sorted(before ^ audited)}')
        if any(_digest(qt / n) != expected.get(n) for n in before):
            raise ValueError(f'Framework differs from the original installer digests: {name}')
        headers = {n for n in before if is_framework_header(n)}
        omitted.update({n: expected[n] for n in headers})
        images = binaries.intersection(before)
        standalone.difference_update(images)
        if signing:
            _check_signature(original)
            shutil.copytree(original, deployed, symlinks=True)
            for version in (deployed / 'Versions').iterdir():
                if not version.is_symlink() and (version / 'Headers').is_dir():
                    shutil.rmtree(version / 'Headers')
            if (deployed / 'Headers').is_symlink():
                (deployed / 'Headers').unlink()
            for file in sorted(images):
                _copy_image(qt / file, destination / file, target)
            _sign(deployed)
        _check_signature(deployed)
        retained, new_links = _inventory(deployed, destination)
        if retained != before - headers or new_links != {n: v for n, v in links.items() if not _sdk_link(n)}:
            raise ValueError(f'Deployed Qt framework files or links differ from the audited inventory: {name}')
        for file in sorted(retained):
            relative = Path(file).relative_to(name).parts
            suffix = relative[2:] if relative[0] == 'Versions' else ()
            if file in images:
                changed[file] = _verify_image(qt / file, destination / file, target, expected[file],
                                              resigned=suffix == (name.stem,))
                continue
            result = _digest(destination / file)
            if expected[file] != result:
                if suffix != ('_CodeSignature', 'CodeResources'):
                    raise ValueError('Framework signing changed an original Qt resource or nested helper: ' + file)
                changed[file] = dict(installer_sha256=expected[file], sha256=result)
    for name in sorted(standalone):
        source, deployed = qt / name, destination / name
        if _digest(source) != expected[name]:
            raise ValueError('Runtime binary differs from the original installer digest: ' + name)
        if signing:
            _copy_image(source, deployed, target)
        if deployed.is_symlink() or not deployed.resolve(strict=True).is_relative_to(destination):
            raise ValueError(f'Deployed binary escapes its runtime directory: {name}')
        changed[name] = _verify_image(source, deployed, target, expected[name])
    return {'schema': 2, 'target': target, 'operation': 'Select target slice, omit framework headers and re-sign',
            'omitted_headers': omitted, 'changed': changed}


def _sign(framework):
    # Signing only the enclosing framework preserves original nested helper entitlements.
    subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', '--timestamp=none', framework], check=True)


def _check_signature(framework):
    subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict',
                    '--all-architectures', framework], check=True)


def stage(qt, destination, files, expected_sha256, binaries, target):
    """Sign writable copies after the installer's exact file set has passed its audit."""
    qt, destination = Path(qt).resolve(), Path(destination).resolve()
    if destination.is_relative_to(qt) or qt.is_relative_to(destination):
        raise ValueError('The deployment workspace must be separate from the original Qt SDK')
    destination.mkdir(parents=True, exist_ok=True)
    # A content-addressed staging directory keeps prior receipts valid when a retry fails.
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        staged = Path(tmp) / 'runtime'
        staged.mkdir()
        evidence = _inspect(qt, staged, files, expected_sha256, binaries, target, signing=True)
        raw = (json.dumps(evidence, sort_keys=True, indent=2) + '\n').encode()
        receipt = staged / 'deployment.json'
        receipt.write_bytes(raw)
        published = destination / hashlib.sha256(raw).hexdigest()
        try:
            staged.rename(published)
        except OSError as error:
            if error.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                raise
        return published / receipt.name


def verify(qt, receipt_path, files, expected_sha256, binaries, target):
    """Replay the release evidence against both the pristine SDK and the actual payload."""
    receipt_path = Path(receipt_path).resolve()
    evidence = _inspect(Path(qt).resolve(), receipt_path.parent, files, expected_sha256, binaries, target, signing=False)
    if evidence != json.loads(receipt_path.read_text()):
        raise ValueError('The Qt framework deployment differs from its signed file receipt')
    return (receipt_path.parent, set(evidence['omitted_headers']),
            {path: row['sha256'] for path, row in evidence['changed'].items()})
