"""Choose the platform-dependent C fragments before embedding package sources."""
import base64
import hashlib
import json
from pathlib import Path
import zlib

from package_target import LINUX, LINUX_ARM64, MAC as DARWIN, TARGETS, is_macos

TEMPLATES = Path(__file__).with_name('templates')


def select(source, target):
    """Expand labelled blocks. The templates themselves remain valid Linux C."""
    if target not in TARGETS:
        raise ValueError('Unknown native template target: ' + str(target))
    family = DARWIN if is_macos(target) else LINUX
    selected = None
    lines = []
    for line in source.splitlines(keepends=True):
        directive = line.rstrip('\n')
        if directive == '#ifdef BQT_DARWIN_TEMPLATE':
            if selected is not None:
                raise ValueError('Nested native platform template blocks')
            selected = DARWIN
        elif directive == '#else // BQT_DARWIN_TEMPLATE':
            if selected != DARWIN:
                raise ValueError('Misplaced native platform template alternative')
            selected = LINUX
        elif directive == '#endif // BQT_DARWIN_TEMPLATE':
            if selected is None:
                raise ValueError('Unexpected end of native platform template block')
            selected = None
        elif selected is None or selected == family:
            lines.append(line)
    if selected is not None:
        raise ValueError('Unterminated native platform template block')
    text = ''.join(lines)
    if is_macos(target):
        arch = target.removeprefix('macos-')
        text = text.replace('@MACOS_ARCH_MACRO@', '__' + arch + '__').replace('@MACOS_ARCH@', arch)
    return text


def effect_template(target):
    text = select((TEMPLATES / 'effects.c').read_text(), target)
    if target == LINUX_ARM64:
        # Keep the template directly compilable by the Linux x86-64 fixture
        # tests. Only the architecture guard depends on this substitution.
        text = text.replace('!defined(__x86_64__)', '!defined(__aarch64__)').replace(
            'Linux x86-64 CPU builds', 'Linux ARM64 CPU builds')
    return text


def installed_libraries(target, modules):
    if is_macos(target):
        # Each retained Mach-O payload loads its own framework dependencies.
        return ''
    if target not in (LINUX, LINUX_ARM64):
        raise ValueError(f'Unsupported installed Qt target: {target}')
    additional = [m for m in modules if m not in ('QtCore', 'QtGui', 'QtWidgets')]
    lines = [f'    void *libraries[{len(additional) + 1}] = {{lib}};']
    for index, module in enumerate(additional, 1):
        lines += [f'    libraries[{index}] = dlopen("libQt6{module[2:]}.so.6", RTLD_NOW | RTLD_LOCAL);',
                  f'    if (!libraries[{index}]) return dlerror();']
    return '\n'.join(lines)


def embed(raw, target, templates=TEMPLATES, frameworks=''):
    """Both platforms decode and atomically cache precisely the bytes validated by the linker."""
    compressed = zlib.compress(raw, level=9)
    encoded = base64.b64encode(compressed).decode('ascii')
    cache_entry = hashlib.sha256(b'bend-qt native module\0' + raw).hexdigest()
    template = select((templates / 'embedded_elf.c').read_text(), target)
    cache = select((templates / 'native_cache.c').read_text(), target)
    filename, mtime = ('native.dylib', 'st_mtimespec') if is_macos(target) else ('native.so', 'st_mtim')
    template = (template.replace('// @CACHE@', cache)
                .replace('@PAYLOAD_FILENAME@', filename).replace('@STAT_MTIME@', mtime)
                .replace('// @FRAMEWORKS@', frameworks)
                .replace('@COMPRESSED_SIZE@', str(len(compressed))).replace('@ELF_SIZE@', str(len(raw)))
                .replace('@CACHE_ID@', cache_entry))
    template = template.replace('// @PAYLOAD@', '\n'.join(json.dumps(encoded[i:i+120])
                                                            for i in range(0, len(encoded), 120)))
    loader = '    const char *payload_error = bqt_load_payload();\n    if (payload_error) return payload_error;'
    return template, loader, dict(compressed_bytes=len(compressed), embedded_c_bytes=len(template.encode()),
                                  cache_entry=cache_entry, consumer_cpp_toolchain=False)
