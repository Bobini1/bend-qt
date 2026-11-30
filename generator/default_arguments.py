"""Trailing native defaults and their interaction with Shiboken lifetime policies."""
import re


SCALARS = {'bool', 'i32', 'u32', 'enum', 'flags', 'enum64', 'flags64', 'i64', 'u64', 'real'}
NULL_DEFAULTS = {'nullptr', '0', 'Q_NULLPTR'}


def policy_inputs(f, retained):
    """Explicit source operands of ownership, retention, and injected PySide hooks."""
    inputs = set()
    for policy in f['policies']:
        if any(policy.get(k) for k in ('reference_count', 'references', 'parent_action', 'target_ownership', 'native_ownership')):
            if policy['index'] > 0:
                inputs.add(policy['index'] - 1)
            if policy.get('parent_action') and policy['parent_index'] > 0:
                inputs.add(policy['parent_index'] - 1)
    for snippet in f.get('snippets', ()):
        inputs.update(int(n) - 1 for n in re.findall(r'%(?:PYARG_)?([1-9]\d*)\b', snippet))
    # The retention plan's slots name Bend inputs. Callers only use this
    # mapping for signatures with one input for each native parameter.
    inputs.update(i for i in (retained.get('input'), retained.get('key'), retained.get('category')) if i is not None)
    for key in ('parents', 'conditional_parents', 'indices'):
        inputs.update(retained.get(key, ()))
    inputs.update(group['input'] for group in retained.get('groups', ()))
    native = retained.get('native', {})
    inputs.update(i for i in (native.get('input'), native.get('parent')) if i is not None)
    return inputs


def variants(m):
    f = m['function']
    args = m['args']
    if f['signal'] or m['default_constructor'] or m.get('outputs') or any(a.get('buffer') for a in args):
        return
    retained = m.get('retention') or {}
    kind = retained.get('custom')
    if retained and (len(args) != len(f['arguments']) or
                     any(p['input'] != i or p['source'] != i for i, p in enumerate(m['parameters']))):
        return
    protected = policy_inputs(f, retained) if retained else set()
    for count in reversed(range(len(args))):
        default = f['arguments'][count].get('native_default')
        if not default:
            break
        if kind == 'constructor_dependencies':
            if any(d['input'] == count for d in retained['dependencies']) and default not in NULL_DEFAULTS:
                break
        elif retained:
            if count in protected:
                break
            if kind != 'handle_property' and args[count]['kind'] not in SCALARS:
                break
        if count == 0 and f['constructor'] and all(a['default'] for a in f['arguments']):
            continue  # The existing zero-argument factory owns this name.
        variant = dict(m, args=args[:count], omitted_defaults=[a['native_default'] for a in f['arguments'][count:]])
        if retained and kind not in ('constructor_dependencies', 'handle_property'):
            variant['full_policy_args'] = args
        yield variant


def expression(g, f, index):
    arg = f['arguments'][index]
    native = arg['type']['cpp'].replace('&', '').strip()
    value = arg['native_default']
    owner = f.get('declaring_class')
    if owner and arg.get('default') == owner + '::' + value:
        value = arg['default']  # Upstream scoped the name; the native default is otherwise untouched.
    if owner in g.classes:
        for member in g.inherited(owner):
            if member['static'] and not member['arguments']:
                value = re.sub(r'(?<![\w:])' + re.escape(member['name']) + r'\s*\(', owner + '::' + member['name'] + '(', value)
    return f'std::remove_cv_t<{native}>{{}}' if value == '{}' else f'static_cast<{native}>({value})'


def full_policy_call(g, m):
    """Keep every native hook on the same full-arity call, including its defaulted scalars."""
    full = m.get('full_policy_args')
    if full is None:
        return m, []
    first = len(m['args'])
    g.argument_capacity = max(g.argument_capacity, len(full))
    lines = []
    for i, t in enumerate(full[first:], first):
        value = expression(g, m['function'], i)
        kind = t['kind']
        slot = f'r->arguments[{i}]'
        if kind in ('flags', 'flags64'):
            value = f'({value}).toInt()'
        if kind == 'real':
            lines.append(f'{slot} = real_bits({value});')
        elif kind in ('enum64', 'flags64', 'i64', 'u64'):
            lines.append(f'{slot} = wide_value(uint64_t({value}));')
        else:
            lines.append(f'{slot}.word = uint32_t({value});')
    return dict(m, args=full, omitted_defaults=[]), lines
