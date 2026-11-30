"""Public projections of the native sequence used for Qt out and inout arguments."""
import overload_names
from documented_parameters import source_names
from public_parameters import identifiers
from return_values import FIELD_OWNERSHIP, ownership_note


def wire(g, native, outputs):
    if not outputs:
        return native
    children = ([] if native['kind'] == 'void' else [native]) + [p['type'] for p in outputs]
    return g.conversions.record(children, prefix='Internal.Outputs_')


def assign(g):
    """Resolve public result names once the overload names and GL variants are known."""
    methods = {(m['class'], overload_names.key(m)): m for m in g.methods}
    for m in g.methods:
        if not m.get('outputs'):
            continue
        record = m['return']
        m['output_record'] = record
        children = record['children']
        if len(children) == 1:
            m['return'] = dict(record, bend=children[0]['bend'], project=record['codec'] + '.arg0')
            continue
        f = m['function']
        owner = overload_names.implementing(m)
        key = overload_names.key(m)
        declaration = methods.get((owner, key))
        lock = getattr(g, 'output_name_lock', g.name_lock)
        public = declaration['bend_name'] if declaration else lock.pinned(owner, key)
        native_names = source_names(f)
        names = [native_names[p['source']] for p in m['outputs']]
        has_return = m['native_return']['kind'] != 'void'
        fields = identifiers(names, reserved={'with', 'release'} | ({'result'} if has_return else set()))
        if has_return:
            fields.insert(0, 'result')
        result = (public or m['bend_name']) + '.Result'
        m['return'] = dict(record, bend=result, field_names=fields, project='Internal.Output.' + result)


def owns_values(t):
    if t['kind'] in ('value', 'object_snapshot', 'byte_view', 'latin1_view', 'std_string') or t.get('owned'):
        return True
    return any(owns_values(child) for child in t.get('children', ()))


def bend(g):
    lines = []
    emitted = {}
    for m in g.methods:
        record = m.get('output_record')
        if record is None:
            continue
        ret = m['return']
        typ, codec = ret['bend'], record['codec']
        children = record['children']
        if len(children) == 1:
            child = children[0]
            if (child.get('children') or child.get('nullable_handle')) and owns_values(child):
                lines += [f'def {m["bend_name"]}.withResult(-A: Type, acquire: Action({typ}), body: {typ} -> Action(A)) -> Action(A):',
                          f'  Action.using({typ}, A, acquire, {child["codec"]}.release, body)', '']
            continue
        fields = ret['field_names']
        shape = codec, fields
        if typ in emitted:
            if emitted[typ] != shape:
                raise ValueError(f'Conflicting public output record {typ}: {emitted[typ]} vs {shape}')
            continue
        emitted[typ] = shape
        members = ', '.join(f'{name}: {child["bend"]}' for name, child in zip(fields, children))
        args = ', '.join(f'v{i}' for i in range(len(fields)))
        lines += [f'type {typ} is Data:', f'  {typ}{{{members}}}', '']
        for i, (name, child) in enumerate(zip(fields, children)):
            if ownership_note(child):
                lines.append(FIELD_OWNERSHIP)
            lines += [f'def {typ}.{name}(value: {typ}) -> {child["bend"]}:', '  match value:',
                      f'    case {typ}{{{args}}}: v{i}', '']
        lines += [f'def {ret["project"]}(value: {codec}) -> {typ}:', '  match value:',
                  f'    case {codec}{{{args}}}: {typ}{{{args}}}', '',
                  f'def {typ}.release(value: {typ}) -> Action(Unit):', '  match value:',
                  f'    case {typ}{{{args}}}: {codec}.release({codec}{{{args}}})', '',
                  f'def {typ}.with(-A: Type, acquire: Action({typ}), body: {typ} -> Action(A)) -> Action(A):',
                  f'  Action.using({typ}, A, acquire, {typ}.release, body)', '']
    return '\n'.join(lines)
