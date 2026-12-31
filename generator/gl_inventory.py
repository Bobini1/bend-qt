"""Restore native OpenGL signatures explicitly rejected by Python's bindings.

The selected classes still come from PySide. A separate additive type system
is needed because Shiboken rejection rules cannot be undone by registration.
Existing upstream signatures and their policies always take precedence.
"""
import hashlib
import json
from pathlib import Path
import re
from backend import command


# Apple's OpenGL headers use fixed-width integers. Shiboken can also
# resolve a typedef all the way to its underlying C++ type. Match the
# same GL command on every LP64 kit, keeping the extracted C++ types for
# native storage and calls. In particular, long and long long are distinct
# C++ types even when both hold a GLint64.
_PRIMITIVES = {
    'int8_t': 'signed char', 'uint8_t': 'unsigned char',
    'int16_t': 'short', 'uint16_t': 'unsigned short',
    'int32_t': 'int', 'uint32_t': 'unsigned int',
    'int64_t': 'long', 'uint64_t': 'unsigned long',
    # Shiboken reports qlonglong in minimalSignature() but long long
    # in the type entry used for buffer conversion, likewise for unsigned.
    'qlonglong': 'long', 'qulonglong': 'unsigned long',
    'long long': 'long', 'unsigned long long': 'unsigned long',
    'GLintptr': 'long', 'GLsizeiptr': 'long',
}
_LOCK_SPELLING = {'unsigned char': 'uchar', 'unsigned short': 'ushort',
                  'unsigned int': 'uint', 'unsigned long': 'ulong'}
_ALIAS = re.compile(r'\b(?:' + '|'.join(_PRIMITIVES) + r')\b')


def primitive(name):
    return _PRIMITIVES.get(name, name)


def lock_identity(function, signature):
    # These are C API commands, not arbitrary C++ overloads. Do not fold
    # width-equivalent native types in other classes or Qt helper methods.
    if not (function['declaring_class'].startswith(('QOpenGLFunctions', 'QOpenGLExtraFunctions'))
            and function['name'].startswith('gl')):
        return signature

    def replace(match):
        name = primitive(match[0])
        return _LOCK_SPELLING.get(name, name)

    return _ALIAS.sub(replace, signature)


def restore(api, headers, extractor, include_paths, work, env):
    classes = [c for c in api['classes'] if c.get('generate') and not c.get('namespace')
               and (c['name'].startswith('QOpenGLFunctions') or c['name'] == 'QOpenGLExtraFunctions')]
    if not classes:
        return
    work = Path(work) / 'additive-opengl'
    work.mkdir(exist_ok=True)
    logs = work / 'extractor'
    logs.mkdir(exist_ok=True)
    system = work / 'typesystem.xml'
    # GL pointer offsets go through intptr_t on Apple and long on Linux.
    # Register the public GL typedefs in this additive system only.
    text = '<typesystem package="BendQtNativeOpenGL">\n'
    text += ''.join(f'  <primitive-type name="{name}"/>\n'
                    for name in ('GLsync', 'GLintptr', 'GLsizeiptr'))
    text += ''.join(f'  <object-type name="{c["name"]}"/>\n' for c in classes)
    text += '</typesystem>\n'
    system.write_text(text)
    native_path = work / 'api.json'
    extracted = command([extractor, headers, system, native_path, logs, *include_paths], env=env)
    (work / 'extraction.log').write_text(extracted.stdout + extracted.stderr)
    native = json.loads(native_path.read_text())
    targets = {c['name']: c for c in classes}
    added = []
    for c in native['classes']:
        target = targets.get(c['name'])
        if target is None:
            continue
        signatures = {s for f in target['functions'] for s in f['source_signatures']}
        for f in c['functions']:
            if not f['public'] or all(s in signatures for s in f['source_signatures']):
                continue
            f['native_inventory_source'] = 'additive-opengl'
            target['functions'].append(f)
            signatures.update(f['source_signatures'])
            added.append({'class': c['name'], 'signature': f['signature'],
                          'source_signatures': f['source_signatures']})
    api.setdefault('additive_extraction', []).append({
        'name': 'additive-opengl', 'type_system_sha256': hashlib.sha256(text.encode()).hexdigest(),
        'header_sha256': hashlib.sha256(Path(headers).read_bytes()).hexdigest(),
        'classes': [c['name'] for c in classes], 'restored_native_signatures': added,
        'reason': 'Explicit upstream rejection or missing primitive registration; Python policy preserved for existing signatures'})
