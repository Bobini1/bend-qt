"""Locate runtime inputs in Qt's ELF kits and signed macOS frameworks."""
from pathlib import Path
import platform
import struct

from package_target import LINUX, LINUX_ARM64, MAC, MAC_X64


def is_native_magic(prefix):
    return prefix[:4] in (b'\x7fELF', b'\xfe\xed\xfa\xce', b'\xce\xfa\xed\xfe',
                          b'\xfe\xed\xfa\xcf', b'\xcf\xfa\xed\xfe',
                          b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca',
                          b'\xca\xfe\xba\xbf', b'\xbf\xba\xfe\xca')


def module_binary(qt, module):
    lib = Path(qt) / 'lib'
    if (lib / 'QtCore.framework').is_dir():
        return lib / (module + '.framework') / module
    return lib / ('libQt6' + module.removeprefix('Qt') + '.so.6')


def elf_target(path):
    with path.open('rb') as binary:
        header = binary.read(20)
    if len(header) != 20 or header[:6] != b'\x7fELF\x02\x01':
        raise ValueError(f'Expected a little-endian 64-bit ELF runtime: {path}')
    machine, = struct.unpack_from('<H', header, 18)
    if machine not in (62, 183):
        raise ValueError(f'Unsupported runtime ELF e_machine {machine} in {path}')
    return LINUX_ARM64 if machine == 183 else LINUX


def target_for_kit(qt, target=None):
    if (Path(qt) / 'lib/QtCore.framework').is_dir():
        inferred = MAC if platform.machine().lower() in ('aarch64', 'arm64') else MAC_X64
        if target and target not in (MAC, MAC_X64):
            raise ValueError(f'A macOS framework kit cannot supply the {target} runtime')
        return target or inferred
    actual = elf_target(module_binary(qt, 'QtCore'))
    if target and target != actual:
        raise ValueError(f'Expected {target} but the Qt kit contains {actual}')
    return actual


def framework_files(qt):
    """Preserve sealed resources and helper bundles under each framework version."""
    for versions in sorted((Path(qt) / 'lib').glob('*.framework/Versions')):
        for version in sorted(versions.iterdir()):
            if version.is_dir() and not version.is_symlink():
                yield from version.rglob('*')


def is_framework_header(name):
    """Qt installs SDK headers alongside the framework's runtime resources."""
    parts = Path(name).parts
    return (len(parts) > 5 and parts[0] == 'lib' and parts[1].endswith('.framework')
            and parts[2] == 'Versions' and parts[4] == 'Headers')


def runtime_data_paths(qt):
    qt = Path(qt)
    paths = [p for top in ('qml', 'resources', 'translations') for p in (qt / top).rglob('*')]
    # Framework symlinks are reconstructed from their link records. Ordinary
    # installed data aliases are audited using their actual installed bytes.
    paths.extend(p for p in framework_files(qt) if not p.is_symlink())
    for path in sorted(paths):
        if not path.is_file():
            continue
        if path.is_symlink() and not path.resolve().is_relative_to(qt.resolve()):
            raise ValueError('A runtime data symlink escapes the Qt installation: ' + str(path))
        with path.open('rb') as stream:
            if path.suffix in ('.o', '.a') or not is_native_magic(stream.read(4)):
                yield path
