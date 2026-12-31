#!/usr/bin/env python3
"""Overload naming rules, the name lock, and the generated package's names.

The synthetic cases exercise generator/overload_names.py directly: merging,
C++ name hiding, default variants, C++-spelled disambiguation, removed-name
tombstones and carry-over. The package section checks the committed lock
against coverage.json. It needs no Qt installation.
"""
from collections import Counter
import json
from pathlib import Path
import re
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'generator'))
import overload_names as names
import distribution_modules
import gl_buffers
import module_partitions
import public_parameters

OUT = ROOT / 'build/qt612/check/overload-names'


def cpp_type(cpp, name, pointers=0):
    return dict(cpp=cpp, name=name, pointers=pointers)


def function(owner, name, params, *, const=False, impl=None, static=False, constructor=False, signal=False):
    signature = f'{name}({", ".join(cpp for cpp, *_ in params)})' + (' const' if const else '')
    return dict(name=name, declaring_class=owner, implementing_class=impl or owner, const=const, static=static,
                constructor=constructor, signal=signal, operator=False, free_operator=None,
                signature=signature, minimal_signature=signature.replace(' ', ''), source_signatures=[signature],
                arguments=[dict(type=cpp_type(cpp, base, ptr), native_default=default)
                           for cpp, base, ptr, _, default in params])


def entry(receiver, f, ret='Unit', count=None):
    params = f['arguments'] if count is None else f['arguments'][:count]
    bend = [p['bend'] for p in PARAMS[id(f)]][:len(params)]
    plan = [dict(input=i, source=i, type=dict(bend=b, rvalue='&&' in f['arguments'][i]['type']['cpp']))
            for i, b in enumerate(bend)]
    m = {'class': receiver, 'function': f, 'args': [{'bend': b} for b in bend], 'return': {'bend': ret},
         'parameters': plan, 'default_constructor': False}
    if count is not None:
        m['omitted_defaults'] = [a['native_default'] for a in f['arguments'][count:]]
    return m


PARAMS = {}


def fn(owner, name, params, **options):
    """params: (cpp, base type, pointers, Bend type, native default)."""
    f = function(owner, name, params, **options)
    PARAMS[id(f)] = [dict(bend=bend) for _, _, _, bend, _ in params]
    return f


class FakeGenerator:
    def __init__(self, methods, bases=None, unbound=None):
        self.methods = methods
        self.bases = bases or {}
        self.classes = {name: {} for name in set(self.bases) | {b for v in self.bases.values() for b in v}}
        self.unbound_overloads = Counter(unbound or {})
        self.excluded_identities = {}

    def all_bases(self, name):
        found = set()
        for base in self.bases.get(name, []):
            found |= {base} | set(self.all_bases(base))
        return sorted(found)

    @staticmethod
    def base_name(m):
        f = m['function']
        return 'new' if f['constructor'] else f['name']


def run(methods, lock=None, **options):
    g = FakeGenerator(methods, **options)
    lock = lock or names.NameLock()
    names.assign(g, lock)
    names.finalize(g, lock)
    return g, lock, {m['function']['signature'] + (f' /{len(m["args"])}' if 'omitted_defaults' in m else ''): m['bend_name']
                     for m in g.methods}


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def raises(action, kind, text):
    try:
        action()
    except kind as error:
        expect(text in str(error), f'Unexpected error: {error}')
        return
    raise AssertionError(f'Expected {kind.__name__}: {text}')


STRING = [('const QString &', 'QString', 0, 'String', '')]


def gl_typedefs():
    # These are the spellings emitted by Shiboken on the two native SDKs.
    for apple, common in [
            ('glGenBuffers(int32_t,uint32_t*)', 'glGenBuffers(int,uint*)'),
            ('glNormal3bv(const int8_t*)', 'glNormal3bv(const signed char*)'),
            ('glGetString(uint32_t)', 'glGetString(uint)'),
            ('glGetInteger64v(uint,qlonglong*)', 'glGetInteger64v(uint,long*)'),
            ('glGetQueryObjectui64v(uint,uint,qulonglong*)', 'glGetQueryObjectui64v(uint,uint,ulong*)'),
            ('glBindBufferRange(uint,uint,uint,GLintptr,GLsizeiptr)', 'glBindBufferRange(uint,uint,uint,long,long)')]:
        f = function('QOpenGLExtraFunctions', apple.split('(')[0], [])
        f['minimal_signature'] = apple
        expect(names.key(dict(function=f)) == common, apple)
        f['declaring_class'] = 'QOther'
        expect(names.key(dict(function=f)) == apple, 'A non-GL overload was folded: ' + apple)

    def array_policy(method, element, index):
        types = [dict(type=dict(name='int32_t', pointers=0)) for _ in range(index)]
        types.append(dict(type=dict(name=element, const=False, pointers=1, reference=0)))
        return gl_buffers.policies(dict(name=method, declaring_class='QOpenGLFunctions_4_5_Core', arguments=types))

    for method, element, native, index in [('glGenProgramPipelines', 'uint32_t', 'unsigned int', 1),
                                          ('glGetInternalformati64v', 'long long', 'long', 4),
                                          ('glGetnPixelMapusv', 'uint16_t', 'unsigned short', 2)]:
        policy = array_policy(method, element, index)
        expect(policy and policy == array_policy(method, native, index), method)
    expect(array_policy('glGetnPixelMapusv', 'uint16_t', 2)[2]['count_divisor'] == 2, 'GLushort size')


def synthetic():
    gl_typedefs()
    # A removed native output must not shift the names of later public
    # arguments. The defaulted overload keeps the names of its retained prefix.
    f = dict(arguments=[dict(name=n) for n in ('x', 'unused', 'where', 'self', 'rowSpan')])
    plan = [dict(source=i, input=j) for i, j in enumerate((0, None, 1, 2, 3))]
    word = dict(bend='U32')
    params = public_parameters.inputs(f, [word] * 3, plan)
    expect([name for name, _ in params] == ['x', 'where_', 'self_'], params)
    inputs = ['', 'arg0', 'arg__3', 'a-b', 'a_b', 'a_b_2', 'state', 'result', 'QSize', 'qoutputrange', 'element']
    types = [word] * 9 + [dict(bend='qoutputrange'), word]
    safe = public_parameters.parameters(inputs, types, 'Maybe<&2, element>')
    expect([n for n, _ in safe] ==
           ['arg0_2', 'arg0', 'arg2', 'a_b', 'a_b_3', 'a_b_2', 'state_', 'result_', 'QSize_',
            'qoutputrange_', 'element_'], safe)
    cases = ['OpenGL SDK typedefs']
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'names.lock.json'
        path.write_text(json.dumps({
            'schema': 2,
            'names': {'QFoo': {'setValue(int)': ['set_value', '(Int32) -> Unit', 'setValue'],
                               'size()': ['size', '() -> Int32']}},
            'removed': {'QFoo': {'oldValue()': {'name': 'old_value', 'allocator_name': 'oldValue',
                                               'shape': '() -> Int32', 'acknowledged': True}}},
        }))
        restored = names.NameLock.load(path)
        expect(restored.pinned('QFoo', 'setValue(int)') == 'QFoo.setValue', restored.names)
        expect(restored.pinned('QFoo', 'size()') == 'QFoo.size', restored.names)
        expect(restored.reserved('QFoo') == {'QFoo.oldValue'}, restored.removed)
        cases.append('pre-release lock restores original live and retired names')
    # Bare name, suffixed overloads, zero-argument entry and default variant.
    size = fn('QFoo', 'size', [])
    resize = fn('QFoo', 'resize', [('int', 'int', 0, 'Int32', ''), ('int', 'int', 0, 'Int32', '0')])
    find = fn('QFoo', 'find', STRING)
    find_char = fn('QFoo', 'find', [('char', 'char', 0, 'Int32', '')])
    find_none = fn('QFoo', 'find', [])
    _, _, got = run([entry('QFoo', size, 'Int32'), entry('QFoo', resize), entry('QFoo', resize, count=1),
                     entry('QFoo', find, 'Bool'), entry('QFoo', find_char, 'Bool'), entry('QFoo', find_none, 'Bool')])
    expect(got['size()'] == 'QFoo.size', got)
    expect(got['resize(int, int)'] == 'QFoo.resize_3' and got['resize(int, int) /1'] == 'QFoo.resize', got)
    expect(got['find(const QString &)'] == 'QFoo.find_2_String' and got['find()'] == 'QFoo.find', got)
    cases.append('bare names and arities of full and defaulted calls')

    # A native signal is a Signal declaration named like the signal, with its
    # own lock identity. Overloads spell their Bend arguments; connectors of
    # the earlier design are tombstoned with their replacement named.
    def declaration(owner, f):
        m = entry(owner, f, 'Signal')
        m['signal_args'], m['args'], m['signal'] = m['args'], [], dict(args=[])
        return m
    INT = ('int', 'int', 0, 'Int32', '')
    changed = fn('QSlider', 'rangeChanged', [INT, INT], signal=True)
    connect_key = 'connect-signal ' + names.native_operators.identity(changed)
    old_lock = names.NameLock(names={'QSlider': {connect_key: ('QSlider.connect_rangeChanged', 'self (Int32, Int32) -> Connection')}})
    g, lock, got = run([declaration('QSlider', changed)], old_lock)
    expect(got == {changed['signature']: 'QSlider.rangeChanged'}, got)
    expect(list(lock.names['QSlider']) == ['signal-descriptor rangeChanged(int,int)'], lock.names['QSlider'])
    expect(lock.removed['QSlider'][connect_key]['reason'] == 'Replaced by Signal.connect and the signal declaration', lock.removed)
    activated = [fn('QCompleter', 'activated', STRING, signal=True),
                 fn('QCompleter', 'activated', [('const QModelIndex &', 'QModelIndex', 0, 'QModelIndex', '')], signal=True)]
    _, _, got = run([declaration('QCompleter', f) for f in activated])
    expect(set(got.values()) == {'QCompleter.activated_0_String', 'QCompleter.activated_0_QModelIndex'}, got)
    cases.append('signal declarations: names, overloads and replaced connectors')

    # QFlags<E> and E share E's Bend type. A name spelling the retired flags
    # type is tombstoned and assigned again; names without it stay pinned.
    def aligned(owner, name, enum, flags, **options):
        f = fn(owner, name, [(f'QFlags<{enum}>' if flags else enum, enum, 0, 'Qt.AlignmentFlag', '')], **options)
        f['arguments'][0]['type'].update(enum=not flags, flags=flags)
        return f
    paint = aligned('QIcon', 'paint', 'Qt::AlignmentFlag', True)
    getter = fn('QLabel', 'alignment', [], const=True)
    old = names.NameLock(names={
        'QIcon': {names.key(entry('QIcon', paint)): ('QIcon.paint__Flags_Qt__AlignmentFlag', 'self (Flags_Qt__AlignmentFlag) -> Unit')},
        'QLabel': {names.key(entry('QLabel', getter)): ('QLabel.alignment', 'self () -> Flags_Qt__AlignmentFlag')}})
    _, lock, got = run([entry('QIcon', paint), entry('QLabel', getter, 'Qt.AlignmentFlag')], old)
    expect(got == {paint['signature']: 'QIcon.paint', getter['signature']: 'QLabel.alignment'}, got)
    expect(lock.unacknowledged() == [('QIcon', 'QIcon.paint__Flags_Qt__AlignmentFlag')], lock.removed)
    expect(lock.removed['QIcon'][names.key(entry('QIcon', paint)) + ' /renamed']['reason'] ==
           'Renamed: the Bend type Flags_Qt__AlignmentFlag no longer exists', lock.removed)
    expect(lock.reshaped and lock.names['QLabel'][names.key(entry('QLabel', getter))] ==
           ('QLabel.alignment', 'self () -> Qt.AlignmentFlag'), lock.names)
    _, again, got = run([entry('QIcon', paint), entry('QLabel', getter, 'Qt.AlignmentFlag')], lock)
    expect(got[paint['signature']] == 'QIcon.paint' and len(again.unacknowledged()) == 1, (got, again.removed))
    single, combined = (aligned('QItem', 'setTextAlignment', 'Qt::AlignmentFlag', flags) for flags in (False, True))
    g, _, got = run([entry('QItem', single), entry('QItem', combined)])
    expect(list(got) == [combined['signature']] and g.merged_overloads[0]['signature'] == single['signature'], got)
    cases.append('flags share their enum type: stale names renamed, QFlags overloads preferred')

    # Bend-equivalent overloads collapse to the owning const-reference form.
    variants = [fn('QFoo', 'setText', [(cpp, base, ptr, 'String', '')])
                for cpp, base, ptr in (('const char *', 'char', 1), ('QString &&', 'QString', 0),
                                       ('QAnyStringView', 'QAnyStringView', 0), ('const QString &', 'QString', 0))]
    g, _, got = run([entry('QFoo', f) for f in variants])
    expect(list(got.items()) == [('setText(const QString &)', 'QFoo.setText')], got)
    expect(len(g.merged_overloads) == 3 and {m['bend_name'] for m in g.merged_overloads} == {'QFoo.setText'}, g.merged_overloads)
    narrow, wide = (fn('QFoo', 'scale', [(cpp, cpp, 0, 'F64', '')]) for cpp in ('float', 'double'))
    _, _, got = run([entry('QFoo', narrow), entry('QFoo', wide)])
    expect(list(got) == ['scale(double)'], got)
    mutable, readonly = fn('QFoo', 'at', [], const=False), fn('QFoo', 'at', [], const=True)
    _, _, got = run([entry('QFoo', readonly, 'Int32'), entry('QFoo', mutable, 'Int32')])
    expect(list(got) == ['at()'], got)
    cases.append('merging prefers owning, wide and non-const overloads')

    # C++ name hiding by a subclass declaration, including a default variant.
    inherited = fn('QBase', 'update', [])
    derived = fn('QBase', 'update', [('const QRect &', 'QRect', 0, 'QRect', 'QRect()')], impl='QDerived')
    g, _, got = run([entry('QDerived', inherited), entry('QDerived', derived), entry('QDerived', derived, count=0)],
                    bases={'QDerived': ['QBase']})
    expect(got == {'update(const QRect &)': 'QDerived.update_2', 'update(const QRect &) /0': 'QDerived.update'}, got)
    expect(g.merged_overloads[0]['reason'].startswith('Hidden'), g.merged_overloads)
    cases.append('derived declarations hide base overloads')

    # Same inputs, different results: variant yields, then C++ spelling.
    full = fn('QDoc', 'setContent', STRING + [('QString *', 'QString', 1, 'String', '')])
    full['arguments'][1]['type']['cpp'] = 'QString *'
    PARAMS[id(full)] = PARAMS[id(full)][:1]
    newer = fn('QDoc', 'setContent', STRING + [('ParseOptions', 'ParseOptions', 0, 'Flags', 'Default')])
    wide_out = fn('QStream', 'readBytes', [('qint64 &', 'qint64', 0, 'Int64', '')])
    narrow_out = fn('QStream', 'readBytes', [('uint &', 'uint', 0, 'U32', '')])
    PARAMS[id(wide_out)] = PARAMS[id(narrow_out)] = []
    g, _, got = run([entry('QDoc', full, 'Outputs'), entry('QDoc', newer, 'Result'), entry('QDoc', newer, 'Result', count=1),
                     entry('QStream', wide_out, 'Int64'), entry('QStream', narrow_out, 'U32')])
    expect(got['setContent(const QString &, QString *)'] == 'QDoc.setContent', got)
    expect(got['setContent(const QString &, ParseOptions)'] == 'QDoc.setContent_3', got)
    expect('setContent(const QString &, ParseOptions) /1' not in got, got)
    expect(got['readBytes(qint64 &)'] == 'QStream.readBytes_1_qint64' and got['readBytes(uint &)'] == 'QStream.readBytes_1_uint', got)
    cases.append('default variants yield; remaining collisions spell C++ types')

    published = fn('QHeader', 'resize', [('int', 'int', 0, 'Int32', '')])
    added = fn('QHeader', 'resize', [])
    _, pinned, _ = run([entry('QHeader', published)])
    _, pinned, got = run([entry('QHeader', published), entry('QHeader', added)], lock=pinned)
    expect(got['resize(int)'] == 'QHeader.resize' and got['resize()'] == 'QHeader.resize_1', got)
    # A locked one-argument form must not erase a newly usable default call.
    defaulted = fn('QDefault', 'resize', [('int', 'int', 0, 'Int32', '1')])
    _, pinned, _ = run([entry('QDefault', defaulted)])
    _, _, got = run([entry('QDefault', defaulted), entry('QDefault', defaulted, count=0)], lock=pinned)
    expect(got['resize(int) /0'] == 'QDefault.resize_1', got)
    cases.append('new parameterless calls preserve published overload names')

    array = fn('QEngine', 'draw', [('const QRect *', 'QRect', 1, 'QRect', '')])
    _, pinned, _ = run([entry('QEngine', array)])
    PARAMS[id(array)] = [dict(bend='List<&2, QRect>')]
    _, pinned, got = run([entry('QEngine', array)], lock=pinned)
    expect(got[array['signature']] == 'QEngine.draw', got)
    expect(pinned.names['QEngine'][names.key(entry('QEngine', array))][1].endswith(' -> Unit')
           and 'List<&2, QRect>' in pinned.names['QEngine'][names.key(entry('QEngine', array))][1], pinned.names)
    expect(len(pinned.reshaped) == 1, pinned.reshaped)
    cases.append('corrected conversions refresh locked shapes while preserving native names')

    # Arity is counted among callable overloads; an unavailable conversion adds no callable input.
    one = fn('QFoo', 'load', STRING)
    _, _, got = run([entry('QFoo', one)], unbound={('QFoo', 'load'): 1})
    expect(got == {'load(const QString &)': 'QFoo.load'}, got)
    cases.append('unbound overloads do not increase the shortest callable arity')

    # Lock: stable rerun, carry-over, tombstones, reservation, round trip.
    copy_old = fn('QFile', 'copy', STRING)
    other = fn('QFile', 'rename', STRING)
    _, lock, got = run([entry('QFile', copy_old, 'Bool'), entry('QFile', other, 'Bool')])
    expect(got['copy(const QString &)'] == 'QFile.copy', got)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'names.lock.json'
        lock.path = path
        lock.write()
        lock = names.NameLock.load(path)
        copy_new = fn('QFile', 'copy', STRING + [('std::optional<Permissions>', 'optional', 0, 'Maybe', 'std::nullopt')])
        _, lock, got = run([entry('QFile', copy_new, 'Bool'), entry('QFile', copy_new, 'Bool', count=1)], lock)
        expect(got['copy(const QString &, std::optional<Permissions>) /1'] == 'QFile.copy', got)
        expect(got['copy(const QString &, std::optional<Permissions>)'] == 'QFile.copy_3', got)
        expect(len(lock.carried) == 1, lock.carried)
        expect([row['name'] for row in lock.removed['QFile'].values()] == ['QFile.rename'], lock.removed)
        expect(lock.unacknowledged() == [('QFile', 'QFile.rename')], lock.unacknowledged())
        cases.append('replacement C++ signatures inherit names with the same Bend shape')
        # A different shape cannot take the reserved name.
        renamed = fn('QFile', 'rename', [('int', 'int', 0, 'Int32', '')])
        _, lock2, got = run([entry('QFile', copy_new, 'Bool'), entry('QFile', copy_new, 'Bool', count=1),
                             entry('QFile', renamed, 'Bool')], lock)
        expect(got['rename(int)'] == 'QFile.rename_2', got)
        lock.write()
        reloaded = names.NameLock.load(path)
        expect(reloaded.names == lock.names and reloaded.removed == lock.removed, 'lock round trip changed rows')
        reloaded.acknowledge()
        expect(not reloaded.unacknowledged(), 'acknowledgement did not apply')
        cases.append('removed names stay reserved and require acknowledgement')

        retired = names.NameLock(path, names={
            'QZulu': {'z()': ('QZulu.z', '() -> Unit'), 'a()': ('QZulu.a', '() -> Unit')},
            'QAlpha': {'old()': ('QAlpha.old', '() -> Unit')}})
        for owner, signature in [('QZulu', 'z()'), ('QZulu', 'a()'), ('QAlpha', 'old()')]:
            retired.retire(owner, signature, 'removed native method')
        retired.removed['QEmpty'] = {}
        retired.names['QZulu']['moved()'] = ('QZulu.moved', '() -> Int32')
        retired.acknowledge()
        before = json.dumps(retired.removed_inventory())
        retired.write()
        persisted = names.NameLock.load(path)
        after = json.dumps(persisted.removed_inventory())
        expect(before == after and 'QEmpty' not in before, 'retirement coverage changed after writing the lock')
        part = SimpleNamespace(lock_owners={'QZulu'}, generator=SimpleNamespace(name_lock=names.NameLock(),
            excluded_identities={('QZulu', 'moved()'): 'implemented in another module'}))
        local = distribution_modules.partition_removed_names(part, retired)
        expect(list(local) == ['QZulu'] and list(local['QZulu']) == ['a()', 'z()'], local)
        expect(all(row['acknowledged'] for row in local['QZulu'].values()), local)
        expect(json.dumps(local) == json.dumps(distribution_modules.partition_removed_names(part, persisted)),
               'partition removals changed after writing the lock')
        cases.append('partition coverage preserves the published retirements across lock round trips')
    corrupt = names.NameLock(names={'QFoo': {'size()': ('QFoo.size', 'self () -> Int32'),
                                             'find()': ('QFoo.size', 'self () -> Bool')}})
    raises(lambda: run([entry('QFoo', size, 'Int32'), entry('QFoo', find_none, 'Bool')], corrupt), ValueError, 'Duplicate public name')
    cases.append('a lock cannot give two C++ functions one name')
    cases += arities_and_positions()
    cases += migrate_lock()
    cases += partition_names()
    cases += shortest_lock_history()
    cases += callback_arities()

    def pixel_overloads(unsigned, lock):
        f = fn('QGL', 'upload', [(unsigned, unsigned, 0, 'U32', ''),
                                  ('const void*', 'void', 1, 'QByteArray', '')])
        m = entry('QGL', f)
        # Pixel-buffer alternatives now participate in ordinary overload naming.
        offset = dict(m, args=[m['args'][0], {'bend': 'GLBufferOffset'}], pixel_buffer_alternative=[1])
        run([m, offset], lock)

    lock = names.NameLock()
    pixel_overloads('uint', lock)
    pixel_overloads('uint32_t', lock)
    expect({row[3] for row in lock.carried} == {'QGL.upload_3_QByteArray', 'QGL.upload_3_GLBufferOffset'}, lock.carried)
    expect(not lock.unacknowledged(), lock.unacknowledged())
    cases.append('pixel-buffer adapters follow their source overload across platform typedef spellings')
    cases += families()
    return cases


def arities_and_positions():
    integer = ('int', 'int', 0, 'Int32', '')
    real = ('double', 'double', 0, 'F64', '')
    text = STRING[0]
    widget = ('QWidget *', 'QWidget', 1, 'QWidget', '')
    align = ('Qt::Alignment', 'Qt::Alignment', 0, 'Qt.AlignmentFlag', 'Qt::Alignment()')
    grid = fn('QGridLayout', 'addWidget', [widget, integer, integer, align])
    single = fn('QGridLayout', 'addWidget', [widget])
    num = [fn('QLabel', 'setNum', [t]) for t in (integer, real)]
    ctor = fn('QSize', 'QSize', [], constructor=True)
    ctor_xy = fn('QSize', 'QSize', [integer, integer], constructor=True)
    static = [fn('QPoint', 'make', p, static=True) for p in ([], [integer])]
    _, _, got = run([entry('QGridLayout', single), entry('QGridLayout', grid), entry('QGridLayout', grid, count=3),
                     *(entry('QLabel', f) for f in num), entry('QSize', ctor), entry('QSize', ctor_xy),
                     *(entry('QPoint', f) for f in static)])
    expect(set(got.values()) == {'QGridLayout.addWidget', 'QGridLayout.addWidget_4', 'QGridLayout.addWidget_5',
                                 'QLabel.setNum_2_Int32', 'QLabel.setNum_2_F64', 'QSize.new', 'QSize.new_2',
                                 'QPoint.make', 'QPoint.make_1'}, got)

    # The distinguishing position can be inside a call. A common prefix,
    # common suffix or receiver contributes to arity, never to the suffix.
    setters = [fn('QGrid', 'place', [widget, t, text]) for t in (integer, real)]
    # Both positions distinguish these; equal-size choices prefer the
    # earliest. Neither String nor F64 is needed in the name.
    copies = [fn('QGrid', 'copy', [integer, text]), fn('QGrid', 'copy', [widget, real])]
    # Here two shapes each contain a unique String at a different position.
    # They need the second type to preserve which argument accepts String.
    matrix = [fn('QGrid', 'offset', [widget, a, b, widget]) for a, b in
              ((integer, integer), (integer, text), (text, integer))]
    inherit = fn('QBase', 'move', [widget, integer])
    specialize = fn('QDerived', 'move', [widget, real])
    rows = [*(entry('QGrid', f) for f in setters + copies + matrix),
            entry('QDerived', inherit), entry('QDerived', specialize)]
    bases = {'QDerived': ['QBase']}
    _, _, got = run(rows, bases=bases)
    for f, expected in zip(setters + copies + matrix + [inherit, specialize],
                           ['QGrid.place_4_Int32', 'QGrid.place_4_F64', 'QGrid.copy_3_Int32', 'QGrid.copy_3_QWidget',
                            'QGrid.offset_5_Int32_Int32', 'QGrid.offset_5_Int32_String', 'QGrid.offset_5_String_Int32',
                            'QDerived.move_3_Int32', 'QDerived.move_3_F64']):
        expect(got[f['signature']] == expected, (expected, got))
    # Distinct outputs can retain two native const overloads with the same
    # input type. Their names carry just the distinguishing native qualifier.
    mut = fn('QGrid', 'access', [integer])
    const = fn('QGrid', 'access', [integer], const=True)
    pair = [entry('QGrid', mut, 'QMutable'), entry('QGrid', const, 'QReadOnly')]
    _, _, native = run(pair)
    expect(native == {'access(int)': 'QGrid.access_2_int',
                      'access(int) const': 'QGrid.access_2_int_const'}, native)
    _, _, reverse = run(list(reversed(rows)), bases=bases)
    expect(reverse == got, (reverse, got))
    return ['visible instance, constructor, static and default arities',
            'minimum distinguishing positions, positional collisions and deterministic inherited names']


def migrate_lock():
    # Preserve the live native identities while removing legacy allocator
    # spellings. Shiboken can now merge float and double into one Bend shape,
    # but both native declarations in this pre-existing lock were public.
    owner = 'QPaint'
    methods = [fn(owner, 'draw', [(cpp, cpp, 0, 'F64', '')]) for cpp in ('float', 'double')]
    retired = dict(name='removed', shape='self () -> Unit', reason='upstream removal', acknowledged=True)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'names.lock.json'
        for schema in (1, 2):
            rows = {}
            for f in methods:
                old = 'draw__' + f['arguments'][0]['type']['cpp']
                rows[names.key(entry(owner, f))] = ([old, 'self (F64) -> Unit'] if schema == 1 else
                                                    [old.replace('__', '_'), 'self (F64) -> Unit', old])
            removal = retired if schema == 1 else dict(retired, name='old_spelling', allocator_name='removed')
            path.write_text(json.dumps(dict(schema=schema, names={owner: rows}, removed={owner: {'removed()': removal}})))
            lock = names.NameLock.load(path)
            _, lock, got = run([entry(owner, f) for f in methods], lock)
            expect(got == {'draw(float)': 'QPaint.draw_2_float', 'draw(double)': 'QPaint.draw_2_double'}, got)
            expect(lock.removed[owner]['removed()'] == dict(retired, name=owner + '.removed'), lock.removed)
            lock.write()
            expected = path.read_bytes()
            expect(json.loads(expected)['schema'] == names.SCHEMA and names.SCHEMA > 2, 'Lock was not migrated')
            _, stable, repeated = run([entry(owner, f) for f in reversed(methods)], names.NameLock.load(path))
            stable.write()
            expect(repeated == got and expected == path.read_bytes(), 'Second generation changed migrated lock')
    return ['schema 1 and pre-release schema 2 migrate both native identities and preserve acknowledged removals']


def partition_names():
    # A member and a free operator can belong to the same class but be
    # collected in separate modules, as with QDataStream and QtWebEngine.
    owner = 'QPaint'
    split = [fn(owner, 'scale', [(cpp, cpp, 0, bend, '')]) for cpp, bend in [('int', 'Int32'), ('double', 'F64')]]
    records = [SimpleNamespace(name=name, api={'classes': [], 'function': f}, profile={}, namespaces={})
               for name, f in zip(('base', 'extra'), split)]

    class Partition(FakeGenerator):
        def __init__(self, api, profile, lock):
            super().__init__([entry(owner, api['function'])])
            self.api, self.classes, self.selected = api, {owner: {}}, [owner]
            self.enums, self.namespaces, self.family_entries = {}, [], []

        def collect(self):
            names.assign(self, self.name_lock)

        def emit(self):
            return '', '', ''

    def generate(records, lock):
        with patch('generate.Generator', Partition), patch('callbacks.prepare'):
            parts = module_partitions.prepare_generators(records, lock, selective=True)
        return distribution_modules.merged_lock(parts, lock)

    _, complete, public = run([entry(owner, f) for f in split])
    expect(set(public.values()) == {'QPaint.scale_2_Int32', 'QPaint.scale_2_F64'}, public)
    for lock in (names.NameLock(), names.NameLock(migrate=True)):
        merged = generate(records, lock)
        expect(merged.names == complete.names, merged.names)
        expect(generate(reversed(records), lock).names == complete.names, 'Partition order changed names')
        expect(generate(records, merged).names == complete.names, 'Second generation changed names')
    return ['fresh, migrating and locked partitions use the complete overload family']


def shortest_lock_history():
    owner = 'QReader'
    text = STRING[0]
    integer = ('int', 'int', 0, 'Int32', '')
    short = fn(owner, 'read', [integer])
    long = fn(owner, 'read', [integer, text])
    zero = fn(owner, 'read', [])
    tied = fn(owner, 'read', [text])
    group = [entry(owner, f) for f in (short, long)]
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'names.lock.json'
        # A pre-existing bare name on the longer native declaration cannot
        # silently change what a published call does during the migration.
        for old, expected in [(short, 'QReader.read'), (long, 'QReader.read_2')]:
            path.write_text(json.dumps({'schema': 1, 'names': {owner: {
                names.key(entry(owner, old)): ['read', names.shape(entry(owner, old))]}}, 'removed': {}}))
            _, migrated, got = run(group, names.NameLock.load(path))
            expect(got == {short['signature']: expected, long['signature']: 'QReader.read_3'}, got)
            if old is long:
                expect('QReader.read' in migrated.reserved(owner), migrated.removed)
            migrated.write()
            _, _, again = run(group, names.NameLock.load(path))
            expect(got == again, (got, again))
        # Once the new shortest rule is published, a future still-shorter
        # call does not claim the existing bare spelling.
        _, lock, published = run(group)
        lock.path = path
        lock.write()
        _, _, future = run([entry(owner, zero), *group], names.NameLock.load(path))
        expect(future == {**published, zero['signature']: 'QReader.read_1'}, future)

    # With tied shortest arities, every callable gets its count and the ties
    # receive distinguishing types. An earlier retirement also reserves its
    # spelling if the next generation has just one shortest callable.
    with_tie = [*group, entry(owner, tied)]
    _, _, got = run(with_tie)
    expect(got == {short['signature']: 'QReader.read_2_Int32', tied['signature']: 'QReader.read_2_String',
                   long['signature']: 'QReader.read_3'}, got)
    removed = dict(name='QReader.read', shape='self (QDevice) -> Bool', reason='upstream removal', acknowledged=True)
    _, lock, got = run(group, names.NameLock(removed={owner: {'read(QDevice)': removed}}))
    expect(got == {short['signature']: 'QReader.read_2', long['signature']: 'QReader.read_3'}
           and lock.reserved(owner) == {'QReader.read'}, (got, lock.removed))
    return ['shortest-call selection respects old bare identities, equal arities, reserved names and future overloads']


def callback_arities():
    import callback_names
    g = FakeGenerator([])
    g.name_lock = names.NameLock()
    g.classes = {'QHost': {'qobject': True}}
    g.inherited = lambda owner: []
    ctors = [fn('QHost', 'QHost', params, constructor=True) for params in ([], STRING)]
    g.callback_classes = [dict(name='QHost', virtuals=[], constructors=[
        dict(function=f, default=not f['arguments'], args=entry('QHost', f)['args']) for f in ctors])]
    g.callback_methods, g.callback_functions = {}, []
    for i, (cpp, bend, static) in enumerate([('int', 'Int32', False), ('double', 'F64', False),
                                              ('bool', 'Bool', True)]):
        # Registering a callback exposes state, S and f. The runtime invocation
        # uses the stored function's own payload to distinguish its type.
        callback = f'std::function<void({cpp})>'
        forward = [] if static else STRING
        f = fn('QHost', 'watch', [*forward, (callback, callback, 0, 'Handler', '')], static=static)
        method = dict(public=f'QHost.Handler.watch_{i}', function=f, args=[dict(bend=bend)], result=dict(bend='Unit'))
        g.callback_methods[i] = method
        g.callback_functions.append(dict(owner='QHost', public=f'QHost.watchWithHandler_{i}', method=method,
                                         forward=[dict(bend=t[3]) for t in forward], callback_position=len(forward),
                                         return_=dict(bend='Unit'), function=f))
    callback_names.assign(g)
    public = {e['name'] for e in g.family_entries}
    expect(public == {'QHost.newOverride', 'QHost.newOverride_1', 'QHost.newAs', 'QHost.newAs_2',
                      'QHost.watchWithHandler_5_Int32', 'QHost.watchWithHandler_5_F64', 'QHost.watchWithHandler',
                      'QHost.Handler.watch_3_Int32', 'QHost.Handler.watch_3_F64', 'QHost.Handler.watch_3_Bool'}, public)
    return ['schema constructors and stored handler arities follow their generated signatures']


def family(owner, base, k, inputs, result='Unit', cpp=None):
    return dict(owner=owner, base=base, key=k, inputs=tuple(inputs), result=result,
                naming_arity=4 if k.startswith('virtual ') else len(inputs),
                cpp=[dict(cpp=c) for c in cpp] if cpp is not None else None)


def run_family(entries, lock=None):
    g = FakeGenerator([])
    lock = lock or names.NameLock()
    names.assign_family(g, lock, entries)
    names.finalize(g, lock)
    return lock, {e['key']: e['name'] for e in entries}


def families():
    cases = []
    entries = [family('QObject', 'Virtual.event', 'virtual event(QEvent*)', ['QEvent'], 'Bool', ['QEvent*']),
               family('QStyle', 'Virtual.polish', 'virtual polish(QWidget*)', ['QWidget'], cpp=['QWidget*']),
               family('QStyle', 'Virtual.polish', 'virtual polish(QPalette&)', ['QPalette'], 'QPalette', ['QPalette&']),
               family('QObject', 'newOverride', 'override /0', [], 'QObject', []),
               family('QObject', 'newOverride', 'override QObject(QObject*)', ['QObject'], 'QObject', ['QObject*']),
               family('QTimer', 'newOverride', 'override QTimer(QObject*)', ['QObject'], 'QTimer', ['QObject*']),
               family('QPaint', 'Virtual.draw', 'virtual draw(float)', ['F64'], cpp=['float']),
               family('QPaint', 'Virtual.draw', 'virtual draw(double)', ['F64'], cpp=['double'])]
    lock, got = run_family(entries)
    expect(got['virtual event(QEvent*)'] == 'QObject.Virtual.event', got)
    expect(got['virtual polish(QWidget*)'] == 'QStyle.Virtual.polish_4_QWidget' and
           got['virtual polish(QPalette&)'] == 'QStyle.Virtual.polish_4_QPalette', got)
    expect(got['override /0'] == 'QObject.newOverride' and got['override QObject(QObject*)'] == 'QObject.newOverride_1', got)
    expect(got['override QTimer(QObject*)'] == 'QTimer.newOverride', got)
    # Virtual overloads are never merged: each one needs its own override.
    expect(got['virtual draw(float)'] == 'QPaint.Virtual.draw_4_float' and
           got['virtual draw(double)'] == 'QPaint.Virtual.draw_4_double', got)
    cases.append('callback families: bare virtuals and overrides, Bend-typed overloads, C++ spelling for collisions')
    # A newly bound overload keeps the published bare name and is suffixed itself.
    added = entries[:1] + [family('QObject', 'Virtual.event', 'virtual event(QEvent*,int)', ['QEvent', 'Int32'], 'Bool', ['QEvent*', 'int'])]
    lock2, got = run_family(added, names.NameLock(names={o: dict(r) for o, r in lock.names.items()}))
    expect(got['virtual event(QEvent*)'] == 'QObject.Virtual.event', got)
    expect(got['virtual event(QEvent*,int)'] == 'QObject.Virtual.event_4_Int32', got)
    expect(('QStyle', 'QStyle.Virtual.polish_4_QWidget') in lock2.unacknowledged(), lock2.unacknowledged())
    cases.append('callback family names are locked and removals are tombstoned')
    # Modules can see different covariant returns on a shared virtual.
    # The public registration and its internal wire decoder must agree.
    public = 'QEvent.Virtual.clone'
    key = 'virtual clone()const'
    records = [names.NameLock(names={'QEvent': {key: (public, shape)}})
               for shape in ('() -> QActionEvent', '() -> QChildEvent')]
    parts = [SimpleNamespace(generator=SimpleNamespace(name_lock=record, classes={})) for record in records]
    module_partitions.family_preferences(parts, records[1])
    code = module_partitions.merge_bend([
        f'def {public}.handle() -> U32:\n  {i}\n\ndef Internal.{public}.invoke() -> U32:\n  {i}\n'
        for i in range(2)], parts[0].bend_preferences)
    expect(code.count('  1\n') == 2 and '  0\n' not in code, code)
    cases.append('virtual registrations and wire decoders share the locked partition')
    raises(lambda: run_family([family('QX', 'Handler.f', 'handler f:a', ['Int32']),
                               family('QX', 'Handler.f', 'handler f:b', ['Int32'])]), ValueError, 'native parameter types')
    cases.append('ambiguous function callbacks are a generation error, never a hash')
    return cases


def check_widget_parent_operations(generated):
    parents = {row['bend_name']: row['operation'] for row in generated
               if '.setParent_2_Maybe_' in row['bend_name']}
    widget_suffix = '.setParent_2_Maybe_QWidget'
    widgets = {name.removesuffix(widget_suffix): op for name, op in parents.items()
               if name.endswith(widget_suffix)}
    expect('QWidget' in widgets and 'QPushButton' in widgets, 'Missing widget parent overloads')
    for owner, operation in widgets.items():
        expect(parents.get(owner + '.setParent_2_Maybe_QObject') == operation,
               f'{owner} must dispatch both parent overloads through QWidget')


def package():
    coverage = json.loads((ROOT / 'packages/qt612/coverage.json').read_text())
    lock = names.NameLock.load(ROOT / 'generator/qt612/names.lock.json')
    generated = coverage['generated']
    public = {m['bend_name'] for m in generated}
    expect(len(public) == len(generated), 'Duplicate generated names')
    check_widget_parent_operations(generated)
    # Every top-level definition, including callback families and adapters.
    source = (ROOT / 'packages/qt612/qt.bend').read_text()
    defined = set(re.findall(r'^def ([A-Za-z0-9_.]+)', source, re.M))
    for method, fields in {
            'QColor.getRgb': ['r', 'g', 'b', 'a'],
            'QColor.getHsv': ['h', 's', 'v', 'a'],
            'QColor.getHsl': ['h', 's', 'l', 'a'],
            'QTransform.inverted': ['result', 'invertible'],
    }.items():
        record = method + '.Result'
        expect(any(row['bend_name'] == method and row['return'] == record for row in generated),
               'Incorrect nominal result type for ' + method)
        expect(all(record + '.' + field in defined for field in fields), 'Missing named output field of ' + record)
    expect(any(row['bend_name'] == 'QStylePainter.drawText_4_QRect' and row['return'] == 'QRect'
               for row in generated), 'Single-output drawText must return QRect')
    clone = re.search(r'^def QEvent\.Virtual\.clone\.handle\((.*)$', source, re.M)
    expect(clone and '~f: S -> Action(Maybe<&2, QChildEvent>)' in clone[1], 'Unexpected event clone handler result')
    expect({'QObject.setObjectName', 'QPushButton.resize_3', 'QPushButton.resize',
            'QPainter.drawLine_2_QLine', 'QPainter.drawLine_2_QLineF', 'QUrl.port_2'} <= public,
           'Missing original method or overload names')
    expect(defined.isdisjoint({'QObject.set_object_name', 'QPainter.draw_linef', 'QUrl.port_or',
                               'QPushButton.resize__q_size', 'QPushButton.resize__QSize', 'QPushButton.resize__Int32_Int32',
                               'QPainter.drawLine__QLine', 'QUrl.port__Int32'}), 'Unexpected pre-release aliases')
    internal_painters = [name for name in defined
                         if name.endswith('.sharedPainter') or '.Virtual.sharedPainter' in name]
    expect(not internal_painters, f'Qt-internal sharedPainter API remains: {internal_painters[:5]}')
    # Native signals are Signal declarations named like the signal, as in PySide.
    signals = {m['bend_name'] for m in generated if 'signal' in m}
    expect({'QAbstractSlider.rangeChanged', 'QObject.destroyed', 'QCompleter.activated_0_String'} <= signals
           and all(m['return'] == 'Signal' for m in generated if 'signal' in m),
           f'Native signal declarations are missing or misnamed: {sorted(signals)[:5]}')
    connectors = sorted(n for n in defined if re.search(r'\.(connect|emit)_[A-Za-z]', n)
                        and not n.startswith(('Signal.', 'Internal.')))
    expect(not connectors, f'Per-signal connectors or emitters remain: {connectors[:5]}')
    # Operation IDs stay inside the raw transport calls. Every definition name,
    # including Internal helpers, callbacks and adapters, is stable and readable.
    legacy = sorted({n for n in defined if re.search(r'_[0-9a-f]{8}(\.|$)|_[0-9]{5,}(\.|$)|_default\d+(\.|$)', n)})
    expect(not legacy, f'Hash, operation or _defaultN names remain: {legacy[:5]}')
    flag_types = sorted(set(re.findall(r'\bFlags_[A-Za-z0-9_]+', (ROOT / 'packages/qt612/qt.bend').read_text())))
    expect(not flag_types, f'QFlags types must use their enum type: {flag_types[:5]}')
    locked = {name for rows in lock.names.values() for name, _ in rows.values()}
    expect(public <= locked, f'Unlocked names: {sorted(public - locked)[:5]}')
    callbacks = coverage['callbacks']
    # The lock pins the virtual family. The report names its callable
    # registration. Check stored function trampolines at their actual defs.
    families = ([m['bend_name'].removesuffix('.handle') for m in callbacks['virtual_methods']] +
                [m['bend_name'] for m in callbacks['function_callbacks']] +
                [n.removeprefix('Internal.').removesuffix('.invoke') for n in defined
                 if n.startswith('Internal.') and '.Handler.' in n and n.endswith('.invoke')])
    # Qt's own callWithCallback methods keep their upstream names. The
    # Handler convention applies to our generated adapter families.
    old_handlers = [n for n in families if '.Callback.' in n or 'WithCallback' in n]
    expect(not old_handlers, f'Legacy callback adapter names remain: {old_handlers[:5]}')
    families = [n for n in families if re.search(r'\.(Virtual|Handler)\.|WithHandler', n)]  # not MessageHandler.message
    expect(families and set(families) <= locked, f'Unlocked callback names: {sorted(set(families) - locked)[:5]}')
    merged = coverage['merged_overloads']
    expect(all(m['bend_name'] in public for m in merged), 'A merged overload names a missing binding')
    unacknowledged = lock.unacknowledged()
    expect(not unacknowledged, 'Removed public names need --acknowledge-removed-names before publication: '
           + ', '.join(name for _, name in unacknowledged[:20]))
    return dict(names=len(public), merged_overloads=len(merged), locked=len(locked),
                removed=sum(len(rows) for rows in lock.removed.values()))


def main():
    receipt = dict(maintainer_test=True, synthetic_cases=synthetic())
    if '--synthetic-only' not in sys.argv:
        receipt['package'] = package()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print('PASS overload names: ' + '; '.join(receipt['synthetic_cases']))


if __name__ == '__main__':
    main()
