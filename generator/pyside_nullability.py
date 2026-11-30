"""Nullability evidence on native pointer positions in the extracted model."""
import ast
from functools import lru_cache

from backend import command


MAPPING = 'sources/shiboken6/shibokenmodule/files.dir/shibokensupport/signature/mapping.py'
NULL_DEFAULTS = {'nullptr', 'Q_NULLPTR', 'NULL', '0', '{}', 'None'}


def optional_returns(source, commit):
    # Read the pinned blob. Importing the module requires the Python bindings.
    text = command(['git', '-C', source, 'show', f'{commit}:{MAPPING}']).stdout
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'missing_optional_return'
                                                for t in node.targets):
            names = ast.literal_eval(node.value)
            if isinstance(names, set) and all(isinstance(name, str) for name in names):
                return names
    raise ValueError(f'Expected the PySide missing_optional_return set in {MAPPING}')


@lru_cache(maxsize=256)
def optional_type(annotation):
    """Only a top-level optional/union permits None for the position itself."""
    if not annotation:
        return False
    try:
        root = ast.parse(annotation, mode='eval').body
    except SyntaxError:
        # modified_type may use C++ syntax.
        return False

    def permits_none(node):
        if isinstance(node, ast.Constant):
            return node.value is None
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            return permits_none(node.left) or permits_none(node.right)
        if isinstance(node, ast.Subscript):
            name = ast.unparse(node.value)
            if name in ('Optional', 'typing.Optional'):
                return True
            if name in ('Union', 'typing.Union'):
                members = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
                return any(permits_none(member) for member in members)
        return False

    return permits_none(root)


def annotate(api, corrections):
    """Attach one decision per pointer, preserving its source and the raw policies."""
    classes = {c['name']: c for c in api['classes']}

    def function(f):
        policies = f.get('policies', ())
        owner = classes.get(f.get('implementing_class') or f.get('declaring_class'))
        fullname = (owner['package'] + '.' + owner['name'].replace('::', '.') + '.'
                    + f.get('binding_name', f['name'])) if owner else ''

        def position(t, index, arg=None):
            if not t.get('pointers'):
                return
            matching = [p for p in policies if p['index'] == index]
            if any(p.get('no_null_pointer') for p in matching):
                state, source = 'required', 'no_null_pointer'
            elif optional_type(t.get('pyi_type')):
                state, source = 'nullable', 'pyi_type'
            elif index == 0 and fullname in corrections:
                state, source = 'nullable', 'optional_return_correction'
            elif arg and (arg.get('default') in NULL_DEFAULTS or arg.get('native_default') in NULL_DEFAULTS):
                state, source = 'nullable', 'null_default'
            else:
                state, source = 'unknown', 'unannotated'
            t['nullability'] = dict(state=state, source=source)

        position(f['return'], 0)
        for index, arg in enumerate(f['arguments'], 1):
            position(arg['type'], index, arg)

    for cls in classes.values():
        for f in cls['functions']:
            function(f)
    for f in api.get('global_functions', ()):
        function(f)
