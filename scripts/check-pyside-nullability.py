#!/usr/bin/env python3
"""Check the PySide nullability evidence and its collected binding inventory."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'generator'))
from coverage_inventory import pointer_nullability
from adapters import pointer_contract
import buffers
import effect_transport
import gl_buffers
import gl_pixel_offsets
import pyside_nullability


class PointerInventoryTest(unittest.TestCase):
    def test_widget_resets_require_affirmative_qt_documentation(self):
        resets = runpy.run_path(str(ROOT / 'scripts/update-qt-widget-nulls.py'))['resets']
        source = r'''
        /*! If \a item is \nullptr, the selection is cleared. */
        void QExample::setItem(QWidget *item) {}
        /*! The \a item must not be \nullptr. */
        void QExample::setRequired(QWidget *item) {}
        /*! The \a item must have a parent that is \nullptr. */
        void QExample::setTopLevel(QWidget *item) {}
        /*! Passing \nullptr clears the item. */
        void QExample::setPair(QWidget *item, QWidget *other) {}
        '''
        self.assertEqual(list(resets(source)), [('QExample', 'setItem(QWidget*)')])

    def test_widget_reset_is_specific_to_the_declaration(self):
        source = dict(name='QCompleter', pointers=1)
        handle = dict(kind='object', name='QCompleter', pointer=True, bend='QCompleter', raw='U32')
        f = dict(name='setCompleter', declaring_class='QLineEdit', arguments=[dict(type=source)],
                 minimal_signature='setCompleter(QCompleter*)')
        self.assertEqual(pointer_contract(f, 1, handle)['bend'], 'Maybe<&2, QCompleter>')
        for other in (dict(f, declaring_class='Other'), dict(f, minimal_signature='setCompleter(QCompleter*,int)')):
            self.assertTrue(pointer_contract(other, 1, handle)['nonnull_handle'])
        source['nullability'] = dict(state='required', source='no_null_pointer')
        self.assertTrue(pointer_contract(f, 1, handle)['nonnull_handle'])

    def test_gl_host_storage_and_pixel_buffer_offsets(self):
        scalar = dict(name='int', cpp='int', pointers=0, reference=0, const=False)
        source = dict(name='void', cpp='const void *', pointers=1, reference=0, const=True)
        methods = []
        for name in ('glTexImage2D', 'glTexSubImage2D'):
            f = dict(name=name, declaring_class='QOpenGLFunctions', constructor=False, signal=False,
                     arguments=[dict(type=t) for t in [scalar] * 8 + [source]],
                     **{'return': dict(name='void', pointers=0)})
            policy = gl_buffers.policies(f)[8]
            data = pointer_contract(f, 9, buffers.convert(None, source, policy))
            methods.append(dict(function=f, bend_name=name, args=[data],
                                parameters=[dict(type=data, source=8, input=0, output=False, mutable=False)],
                                native_return=dict(kind='void'), **{'return': dict(kind='void')}))
        g = SimpleNamespace(methods=methods, types={})
        gl_pixel_offsets.expand(g)
        nullable, required, *offsets = [m['args'][0] for m in g.methods]
        self.assertEqual(nullable['bend'], 'Maybe<&2, QByteArray>')
        self.assertEqual(effect_transport.arguments('data', nullable),
                         ['Internal.Pointer.word(QByteArray, QByteArray.word, data)'])
        self.assertEqual(required['bend'], 'QByteArray')
        self.assertEqual([o['bend'] for o in offsets], ['GLBufferOffset', 'GLBufferOffset'])
        self.assertEqual(pointer_nullability([g])['positions'], [])

    def test_public_argument_and_return_contract(self):
        source = dict(name='QObject', pointers=1)
        handle = dict(name='QObject', kind='object', pointer=True, bend='QObject', raw='U32')
        function = dict(name='peer', declaring_class='Example', arguments=[dict(type=source)],
                        **{'return': source})
        self.assertTrue(pointer_contract(function, 1, handle)['nonnull_handle'])
        self.assertEqual(pointer_contract(function, 0, handle)['bend'], 'Maybe<&2, QObject>')
        for state, expected in (('nullable', 'Maybe<&2, QObject>'), ('required', 'QObject')):
            source['nullability'] = dict(state=state, source='pyi_type')
            for index in (0, 1):
                self.assertEqual(pointer_contract(function, index, handle)['bend'], expected)
        source.update(pointers=0, reference=1)
        self.assertIs(pointer_contract(function, 0, handle), handle)

    def test_unique_published_positions_and_conflicts(self):
        handle = dict(kind='object', name='QObject', pointer=True)
        source = dict(name='QObject', pointers=1)
        annotated = dict(source, nullability=dict(state='nullable', source='pyi_type'))
        f = dict(name='select', implementing_class='QWidget', declaring_class='QWidget', operator=False,
                 constructor=False, minimal_signature='select(int,QObject*,QObject*,QObject&,QObject**)',
                 arguments=[dict(type=t) for t in (dict(pointers=0), annotated, source,
                                                    dict(source, pointers=0, reference=1),
                                                    dict(source, pointers=2))], **{'return': annotated})
        # Source argument 1 is hidden, so the first Bend argument maps to native index 2.
        args = [dict(handle, required_pointer=True), handle, handle, handle]
        plan = [dict(input=i, source=i + 1, type=t) for i, t in enumerate(args)]
        method = dict(function=f, args=args, parameters=plan, **{'return': handle})
        signal_f = dict(f, minimal_signature='changed(QObject*)', arguments=[dict(type=source)],
                        **{'return': dict(name='void', pointers=0)})
        signal = dict(function=signal_f, signal_args=[handle])
        virtual = dict(f, minimal_signature='activeOwner()', arguments=[])
        proxy = dict(constructors=[], virtuals=[dict(function=virtual, args=[], native_result=handle)])
        first = SimpleNamespace(methods=[method, signal], callback_classes=[proxy])
        second = SimpleNamespace(methods=[method, dict(method, args=args[:1])])
        report = pointer_nullability([first, second])
        self.assertEqual(report, pointer_nullability([second, first]))
        self.assertEqual(report['counts'], dict(nullable=2, required=0, unknown=2, conflict=1))
        positions = {(p['signature'], p['index']): p for p in report['positions']}
        conflict = positions[(f['minimal_signature'], 2)]
        self.assertEqual(conflict['evidence'], dict(nullable=['pyi_type'], required=['adapter_required_pointer']))
        self.assertEqual(positions[(f['minimal_signature'], 3)]['state'], 'unknown')

    def test_stored_function_context_uses_audited_contract(self):
        source = dict(name='QObject', pointers=1)
        handle = dict(kind='object', name='QObject', pointer=True, bend='QObject', raw='U32')
        f = dict(name='get', declaring_class='QRestAccessManager', operator=False, constructor=False,
                 minimal_signature='get(Request,QObject*,Callable)', arguments=[
                     dict(name='request', type=dict(name='Request', pointers=0)),
                     dict(name='context', type=source), dict(name='handler', type=dict(pointers=0))],
                 **{'return': dict(name='void', pointers=0)})
        callback = dict(function=f, callback_position=2, return_=dict(kind='void'),
                        forward=[dict(kind='value'), pointer_contract(f, 2, handle)])
        report = pointer_nullability([SimpleNamespace(methods=[], callback_functions=[callback])])
        self.assertEqual(len(report['positions']), 1)
        position = report['positions'][0]
        self.assertEqual((position['index'], position['public']), (2, ['nullable']))
        self.assertEqual(position['evidence'], dict(nullable=['adapter_nullable_argument']))

    def test_convenience_pointer_default_appears_in_coverage(self):
        source = dict(name='QObject', pointers=1)
        f = dict(name='Example', declaring_class='Example', constructor=True, operator=False,
                 minimal_signature='Example(QObject*)',
                 arguments=[dict(name='parent', native_default='nullptr', type=source)])
        handle = dict(kind='object', name='QObject', pointer=True, bend='QObject', raw='U32')
        pointer = pointer_contract(f, 1, handle)
        method = dict(function=f, args=[pointer], parameters=[dict(source=0, input=0)],
                      **{'return': handle})
        report = pointer_nullability([SimpleNamespace(methods=[method])])
        position, = report['positions']
        self.assertEqual((position['state'], position['public']), ('nullable', ['nullable']))
        self.assertEqual(position['evidence'], dict(nullable=['adapter_null_default']))


class PySideEvidenceTest(unittest.TestCase):
    def test_only_outer_type_can_be_absent(self):
        for t in ('Optional[QObject]', 'typing.Optional[QObject]', 'QObject | None',
                  'Union[Callable[[int], Any], None]', 'typing.Union[QObject, str | None]'):
            self.assertTrue(pyside_nullability.optional_type(t), t)
        for t in ('str', 'Any', 'std::optional<QObject*>', 'tuple[Optional[QObject], bool]',
                  'List[QObject | None]', 'Union[int, Callable[[], None]]'):
            self.assertFalse(pyside_nullability.optional_type(t), t)

    def test_overload_positions_and_correction_scope(self):
        def pointer(annotation=''):
            return dict(pointers=1, pyi_type=annotation)

        def method(owner, ret, **extra):
            return dict(name='style', binding_name='setStyle', implementing_class=owner,
                        arguments=[], **{'return': ret}, **extra)

        base = method('QApplication', pointer())
        inherited = method('QApplication', pointer())
        overload = method('QApplication', dict(pointers=0))
        overload['arguments'] = [
            dict(type=pointer(), native_default='0'),
            dict(type=pointer('typing.Optional[QObject]')),
            dict(type=pointer('Optional[QObject]'), default='nullptr'),
            dict(type=pointer()),
        ]
        overload['policies'] = [dict(index=3, no_null_pointer=True)]
        unrelated = method('Other::QApplication', pointer())
        api = dict(classes=[
            dict(name='QApplication', package='PySide6.QtWidgets', functions=[base, overload]),
            dict(name='Subclass', package='Custom', functions=[inherited]),
            dict(name='Other::QApplication', package='Other', functions=[unrelated])])
        pyside_nullability.annotate(api, {'PySide6.QtWidgets.QApplication.setStyle'})
        for function in (base, inherited):
            self.assertEqual(function['return']['nullability']['source'], 'optional_return_correction')
        self.assertNotIn('nullability', overload['return'])
        self.assertEqual(unrelated['return']['nullability']['state'], 'unknown')
        self.assertEqual([a['type']['nullability']['source'] for a in overload['arguments']],
                         ['null_default', 'pyi_type', 'no_null_pointer', 'unannotated'])


if __name__ == '__main__':
    unittest.main()
