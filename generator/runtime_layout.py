"""Locate runtime inputs in Qt's ELF kits and signed macOS frameworks."""
from itertools import chain
from pathlib import Path
import platform
import struct

from package_target import LINUX, LINUX_ARM64, MAC, MAC_X64


def is_native_magic(prefix):
    return prefix[:4] in (b'\x7fELF', b'\xfe\xed\xfa\xcf', b'\xcf\xfa\xed\xfe',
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


def runtime_data_paths(qt):
    qt = Path(qt)
    paths = (p for top in ('qml', 'resources', 'translations') for p in (qt / top).rglob('*'))
    for path in sorted(chain(paths, framework_files(qt))):
        if not path.is_file() or path.is_symlink():
            continue
        with path.open('rb') as stream:
            if path.suffix in ('.o', '.a') or not is_native_magic(stream.read(4)):
                yield path
