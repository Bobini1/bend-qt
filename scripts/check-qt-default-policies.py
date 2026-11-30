#!/usr/bin/env python3
"""Check default arities against lifetime operands and the pinned Qt extraction."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'generator'))
import coverage_inventory
import default_arguments
from generate import Generator
import overload_names


def check_policy_operands():
    args = [dict(kind='object'), dict(kind='i32'), dict(kind='flags')]
    native = [dict(default=d, native_default=d) for d in ('', '0', '{}')]
    f = dict(signal=False, constructor=False, arguments=native, policies=[])
    m = dict(function=f, args=args, default_constructor=False,
             parameters=[dict(source=i, input=i) for i in range(len(args))])

    def arities(retention, policies=(), snippets=(), args=args):
        method = dict(m, function=dict(f, policies=policies, snippets=snippets), retention=retention, args=args)
        return [len(v['args']) for v in default_arguments.variants(method)]

    groups = dict(custom='groups', groups=[dict(input=0)])
    assert arities(groups) == [2, 1]
    assert arities(dict(groups, conditional_parents=[1])) == [2]
    assert arities(dict(groups, groups=[dict(input=1)])) == [2]
    assert arities(dict(custom='parent', indices=[2])) == []
    assert arities(dict(custom='handle_property', input=0, key=1)) == [2]
    assert arities(groups, [dict(index=1, parent_action=1, parent_index=2)]) == [2]
    assert arities(groups, [dict(index=2, target_ownership=3)]) == [2]
    assert arities(groups, [dict(index=3, reference_count=True)]) == []
    assert arities(groups, snippets=['addLayoutOwnership(%CPPSELF, %2);']) == [2]
    assert arities(groups, args=[args[0], args[1], dict(kind='object')]) == []
    dependencies = dict(custom='constructor_dependencies', dependencies=[dict(input=2)])
    ctor = dict(m, function=dict(f, constructor=True), retention=dependencies)
    assert not list(default_arguments.variants(ctor))  # The default {} is not an observed null handle.


def scoped_generator(work, group, owners):
    api = json.loads((work / 'modules' / group / 'scoped-api.json').read_text())
    profile = json.loads((ROOT / 'generator/qt612/profile.json').read_text())
    g = Generator(api, profile)
    g.selected = sorted(owners)
    g.namespaces = []
    g.collect()
    return g


def check_layouts(work):
    g = scoped_generator(work, 'Widgets', ['QGridLayout', 'QVBoxLayout', 'QListWidgetItem', 'QMenuBar'])
    methods = {m['bend_name']: m for m in g.methods}
    for owner, count in [('QGridLayout', 3), ('QGridLayout', 5), ('QVBoxLayout', 2)]:
        short = methods[f'{owner}.addWidget_{count + 1}']
        full = methods[f'{owner}.addWidget_{count + 2}']
        assert short['retention'] == full['retention']
        assert short['omitted_defaults'] == ['Qt::Alignment()']
        assert short['args'] == full['args'][:count]
        g.method_case(full, 100)
        g.method_case(short, 100)
        original, defaulted = g.cases[-2:]
        lines = defaulted.splitlines()
        assert f'r->arguments[{count}].word' in lines[1] and 'Qt::Alignment()' in lines[1]
        assert original.splitlines() == [lines[0], *lines[2:]]
        assert 'native_layout_widget_idle' in original and 'retention_batch.finish' in original
    assert 'QVBoxLayout.addWidget' in methods
    constructor = methods['QListWidgetItem.new_2_String']
    assert constructor['retention']['native']['parent'] == 1
    assert not any(m['class'] == 'QListWidgetItem' and m['function']['constructor'] and
                   [a['bend'] for a in m['args']] == ['String'] for m in g.methods)
    # The defaulted corner also selects the previous widget in the ownership
    # check. Both that lookup and the native setter must see Qt's default.
    short = methods['QMenuBar.setCornerWidget_2']
    full = methods['QMenuBar.setCornerWidget_3']
    g.method_case(full, 100)
    g.method_case(short, 100)
    lines = g.cases[-1].splitlines()
    assert 'Qt::TopRightCorner' in lines[1]
    assert 'self->cornerWidget(' in g.cases[-2]
    assert g.cases[-2].splitlines() == [lines[0], *lines[2:]]


def check_dbus(work):
    owners = {'QDBusAbstractInterface', 'QDBusConnectionInterface', 'QDBusInterface'}
    g = scoped_generator(work, 'base', owners)
    name = 'internalConstCall'
    assert not any(m['function']['name'] == name for m in g.methods)
    assert {m['class'] for m in g.methods if m['function']['name'] == 'callWithArgumentList'} == owners
    rejected = {m['class'] for m in g.excluded if m['signature'].startswith(name + '(') and
                'use callWithArgumentList' in m['reason']}
    assert rejected == owners
    f = next(f for f in g.classes['QDBusAbstractInterface']['functions'] if f['name'] == name)
    row = coverage_inventory.source_classification(f)
    assert row['category'] == 'qt_internal_api_excluded' and not row['supported']
    for owner in owners:
        for suffix in ('', ' /2'):
            reason = overload_names.removal_reason(g, owner, f['minimal_signature'] + suffix)
            assert reason == 'Qt-internal D-Bus proxy hook; use callWithArgumentList'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT / 'build/qt612',
                        help='existing Qt 6.12 work directory containing the Widgets and base scoped extractions')
    args = parser.parse_args()
    check_policy_operands()
    check_layouts(args.work)
    check_dbus(args.work)
    print('Lifetime-safe layout defaults and D-Bus proxy exclusions verified.')
