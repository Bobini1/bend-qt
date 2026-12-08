"""Emit the installed-Qt macOS loader for a validated, signed Mach-O binding."""
import hashlib
import json

import target_templates


def embed(native, frameworks, target):
    """Preserve the framework dependency order computed from the target kit."""
    from embedded_macho import FRAMEWORK
    names = []
    for framework in frameworks:
        if not FRAMEWORK.fullmatch(framework):
            raise ValueError('Invalid Qt framework install name: ' + framework)
        names.append('        ' + json.dumps(framework.removeprefix('@rpath/')) + ',')
    raw = native.read_bytes()
    source, loader, metadata = target_templates.embed(raw, target, frameworks='\n'.join(names))
    helpers = (target_templates.TEMPLATES / 'darwin_frameworks.c').read_text()
    source = target_templates.select(helpers, target) + '\n' + source
    arch = target.removeprefix('macos-')
    metadata.update(format='embedded-zlib-macho-' + arch, macho_bytes=len(raw), embedded_c_bytes=len(source.encode()),
                    macho_sha256=hashlib.sha256(raw).hexdigest(), frameworks=list(frameworks))
    return source, loader, metadata
