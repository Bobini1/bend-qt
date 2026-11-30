#!/usr/bin/env python3
"""Check the output types and wire projections used by the Qt generator."""
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'generator'))
from conversions import Conversions
from documented_parameters import source_names
import effect_transport
import output_results
from overload_names import NameLock


class OutputResultTests(unittest.TestCase):
    def setUp(self):
        self.g = SimpleNamespace(classes={}, methods=[], name_lock=NameLock(),
                                 argument_capacity=0, effects=[], bend=[])
        self.g.conversions = Conversions(self.g)

    def method(self, name, native, fields, *, owner='Owner', declaring=None):
        function = dict(name=name, declaring_class=declaring or owner, minimal_signature=name + '()',
                        arguments=[{'name': label} for label, _ in fields], operator=False, signal=False)
        outputs = [dict(source=i, type=t) for i, (_, t) in enumerate(fields)]
        m = dict(bend_name=owner + '.' + name, function=function, args=[], outputs=outputs,
                 native_return=native, **{'class': owner, 'return': output_results.wire(self.g, native, outputs)})
        self.g.methods.append(m)
        return m

    def test_direct_and_record_projections(self):
        text = dict(kind='string', bend='String', cpp='QString', raw='String')
        void = dict(kind='void', bend='Unit', raw='Unit')
        scalar = self.method('fix', void, [('text', text)])
        status = dict(kind='bool', bend='Bool', raw='U32', cpp='bool')
        original = self.method('read', status, [('result', text), ('name', text)])
        inherited = self.method('read', status, [('result', text), ('name', text)],
                                owner='Derived', declaring='Owner')
        output_results.assign(self.g)
        self.assertEqual(scalar['return']['bend'], 'String')
        self.assertEqual(scalar['return']['raw'], 'Wire')
        self.assertEqual(original['return']['field_names'], ['result', 'result_', 'name'])
        self.assertEqual(inherited['return']['bend'], 'Owner.read.Result')
        self.assertIs(original['output_record']['children'][0], status)
        declarations = output_results.bend(self.g)
        self.assertEqual(declarations.count('type Owner.read.Result is Data:'), 1)
        self.assertIn('Internal.Outputs_Bool_String_String.release(', declarations)
        effect_transport.emit(self.g, scalar['bend_name'], [], scalar['return'], 42)
        wrapper = '\n'.join(self.g.bend)
        self.assertIn('def Owner.fix() -> Action(String)', wrapper)
        self.assertIn('Internal.Outputs_String.arg0, Internal.Outputs_String.wrap(result)', wrapper)

    def test_direct_owning_collection_scope(self):
        self.g.classes['QVariant'] = {}
        value = self.g.conversions.register(dict(kind='value', name='QVariant', bend='QVariant', raw='U32'))
        items = dict(kind='list', bend='List<&2, QVariant>', raw='Wire', children=[value], codec='List_QVariant')
        self.method('fill', dict(kind='void', bend='Unit'), [('items', items)])
        output_results.assign(self.g)
        source = output_results.bend(self.g)
        self.assertIn('def Owner.fill.withResult(', source)
        self.assertIn('List_QVariant.release, body)', source)

    def test_names_from_the_documented_signature(self):
        function = dict(declaring_class='QValidator', minimal_signature='validate(QString&,int&)const',
                        arguments=[{'name': 'arg__1'}, {'name': 'arg__2'}])
        self.assertEqual(source_names(function), ['input', 'pos'])
        function['arguments'][0]['name'] = 'text'
        self.assertEqual(source_names(function), ['text', 'pos'])
        function['minimal_signature'] = 'validate(QString&,int&,double)const'
        self.assertEqual(source_names(function), ['text', 'arg__2'])


if __name__ == '__main__':
    unittest.main()
