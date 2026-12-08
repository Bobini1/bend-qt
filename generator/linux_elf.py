"""ELF ABI details for the native Linux packages."""
from dataclasses import dataclass

import package_target


@dataclass(frozen=True)
class ElfABI:
    triple: str
    file_format: str
    machine: int
    interpreter: str
    relocations: frozenset


ABIS = {
    package_target.LINUX: ElfABI(
        'x86_64-linux-gnu', 'elf64-x86-64', 62, 'ld-linux-x86-64.so.2',
        frozenset({'R_X86_64_64', 'R_X86_64_RELATIVE', 'R_X86_64_GLOB_DAT', 'R_X86_64_JUMP_SLOT',
                   'R_X86_64_DTPMOD64', 'R_X86_64_DTPOFF64', 'R_X86_64_TPOFF64',
                   'R_X86_64_IRELATIVE', 'R_X86_64_NONE'})),
    package_target.LINUX_ARM64: ElfABI(
        'aarch64-linux-gnu', 'elf64-littleaarch64', 183, 'ld-linux-aarch64.so.1',
        frozenset({'R_AARCH64_ABS64', 'R_AARCH64_RELATIVE', 'R_AARCH64_GLOB_DAT', 'R_AARCH64_JUMP_SLOT',
                   'R_AARCH64_TLS_DTPMOD64', 'R_AARCH64_TLS_DTPREL64', 'R_AARCH64_TLS_TPREL64',
                   'R_AARCH64_TLSDESC', 'R_AARCH64_IRELATIVE', 'R_AARCH64_NONE'})),
}


def validate_format(metadata, target):
    actual = metadata['FileSummary']['Format']
    if actual != ABIS[target].file_format:
        raise RuntimeError(f'Unexpected ELF format for {target}: {actual}')


def validate_relocations(metadata, target):
    validate_format(metadata, target)
    names = {item['Relocation']['Type']['Name']
             for section in metadata['Relocations'] for item in section['Relocs']}
    unsupported = names - ABIS[target].relocations
    if unsupported:
        raise RuntimeError(f'Unsupported native ELF relocations for {target}: {sorted(unsupported)}')
    return sorted(names)
