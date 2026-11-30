"""Public Bend identifiers for native argument and output names."""
import re
from documented_parameters import source_names


KEYWORDS = frozenset(('as', 'case', 'def', 'do', 'for', 'import', 'is', 'law', 'match',
                      'return', 'type', 'where', 'Data', 'Type', 'Kind', 'Quant'))
WRAPPER_NAMES = frozenset(('self', 'state', 'scope', 'result', 'word', 'pair', 'schema',
                           'declaration', 'f', 'S', 'bool_word', 'bool_wrap', 'run'))


def identifiers(names, reserved=()):
    """Keep native spelling where possible; never shadow a keyword or a sibling."""
    forbidden = KEYWORDS.union(reserved)
    preferred = []
    for raw in names:
        name = re.sub(r'[^A-Za-z0-9_]+', '_', raw or '')
        if (not re.fullmatch(r'[A-Za-z_][a-zA-Z0-9_]*', name) or not name.strip('_')
                or re.fullmatch(r'arg__\d+', name)):
            name = ''
        elif name in forbidden:
            name += '_'
        preferred.append(name)
    # A synthesized argument must not take an informative name from a later
    # parameter, including an explicit overload argument called arg0.
    native = set(preferred)
    used = set(forbidden)
    result = []
    for i, name in enumerate(preferred):
        base = name or f'arg{i}'
        candidate = base
        n = 2
        while candidate in used or (candidate in native and candidate != name):
            candidate = f'{base}_{n}'
            n += 1
        used.add(candidate)
        result.append(candidate)
    return result


def parameters(names, types, *other_types):
    # ApiExtractor also reports names such as QSize on synthetic constructors.
    # Such a local can shadow a Bend type needed by the signature or body.
    type_names = {name for name in names if name and name[0].isupper()}
    for spelling in [*(t['bend'] for t in types), *other_types]:
        type_names.update(re.findall(r'[A-Za-z_][A-Za-z0-9_]*', spelling))
    return list(zip(identifiers(names, WRAPPER_NAMES | type_names), types, strict=True))


def inputs(function, types, plan, *other_types):
    """Join visible inputs to the native declaration after output/default adaptation."""
    names = [''] * len(types)
    native = source_names(function)
    for p in plan:
        i = p['input']
        if i is not None and i < len(types):
            names[i] = native[p['source']]
    return parameters(names, types, *other_types)
