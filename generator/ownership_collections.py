"""Ownership operations whose Qt contract is not represented by QObject.parent.

The collection getter is the acceptance test. Native ownership is changed only
after that test, and retention reservations happen before calling into Qt.
"""


def member_lists(g, owner):
    """Public collection getters and their native element types."""
    for f in g.classes[owner]['functions']:
        result = f['return']
        if (f['public'] and not f['removed'] and not f['arguments'] and result['name'] == 'QList'
                and len(result['instantiations']) == 1):
            item = result['instantiations'][0]
            if item['pointers'] == 1:
                yield f['name'], item['name']


def chart_series(g, owner):
    """Match take(T*) to the series' public list of T* in the extracted API."""
    if not owner.startswith('Charts::') or not owner.endswith('Series'):
        return None
    taken = {f['arguments'][0]['type']['name'] for f in g.classes[owner]['functions']
             if f['name'] == 'take' and f['public'] and not f['removed'] and len(f['arguments']) == 1
             and f['arguments'][0]['type']['pointers'] == 1}
    return next(((target, getter) for getter, target in member_lists(g, owner) if target in taken), None)


GRAPH_OWNERS = ('Q3DGraphsWidgetItem', 'DataVisualization::QAbstract3DGraph')
CHARTS = ('Charts::QChart', 'Charts::QPolarChart')


def graph_axes(g, owner):
    # The concrete 3D graphs declare their own axis types. Discover the
    # collection on each graph instead of enumerating bars, scatter, etc.
    return (any(base in GRAPH_OWNERS for base in g.classes[owner]['bases'])
            and 'axes' in dict(member_lists(g, owner)))


def policy(g, name, f, args):
    from retention import _group
    declaring, method = f['declaring_class'], f['name']
    spec = None
    series = chart_series(g, declaring) if method in ('append', 'insert', 'take', 'remove', 'clear') else None
    if series:
        target, getter = series
        # QPieSeries also has a factory append(label, value) returning a new slice.
        if not args or args[-1].get('name') == target or (args[-1]['kind'] == 'list'
                and args[-1]['children'][0].get('name') == target):
            spec = (target, getter, 'add' if method in ('append', 'insert') else 'take' if method == 'take' else 'delete')
    if declaring in CHARTS and method in ('addAxis', 'removeAxis', 'setAxisX', 'setAxisY', 'createDefaultAxes'):
        spec = ('Charts::QAbstractAxis', 'axes', 'take' if method == 'removeAxis' else 'add' if args else 'delete')
    if declaring == 'QBarSeries' and method in ('append', 'insert', 'replace', 'take', 'remove', 'removeMultiple', 'clear'):
        spec = ('QBarSet', 'barSets', 'add' if method in ('append', 'insert', 'replace') else 'take' if method == 'take' else 'delete')
    if declaring == 'Qt3DCore::QAspectEngine' and method in ('registerAspect', 'unregisterAspect'):
        if args and args[0].get('name') == 'Qt3DCore::QAbstractAspect':
            spec = ('Qt3DCore::QAbstractAspect', 'aspects', 'add' if method == 'registerAspect' else 'delete')
    if method in ('addAxis', 'releaseAxis', 'setRowAxis', 'setColumnAxis', 'setValueAxis',
                  'setAxisX', 'setAxisY', 'setAxisZ') and graph_axes(g, declaring):
        spec = (args[0]['name'], 'axes', 'take' if method == 'releaseAxis' else 'add')
    if declaring in GRAPH_OWNERS:
        for stem, getter in (('InputHandler', 'inputHandlers'), ('Theme', 'themes'), ('CustomItem', 'customItems')):
            if method in ('add' + stem, 'release' + stem, 'setActive' + stem):
                spec = (args[0]['name'], getter, 'take' if method.startswith('release') else 'add')
        if method in ('removeCustomItem', 'removeCustomItems', 'removeCustomItemAt'):
            spec = (dict(member_lists(g, declaring))['customItems'], 'customItems', 'delete')
    if spec:
        target, getter, operation = spec
        indices = [i for i, a in enumerate(args) if a.get('name') == target or
                   (a['kind'] == 'list' and a.get('children') and a['children'][0].get('name') == target)]
        index = indices[-1] if indices else None
        bulk = index is not None and args[index]['kind'] == 'list'
        # Only transfers need a membership observer. A clear or reset can
        # exist in a partition that doesn't bind the collection's element type.
        if index is None or operation == 'delete':
            group = dict(input=index, bulk=bulk)
        else:
            # Setters accepting subclasses share the observer for the getter's
            # element type (e.g. category and value axes in the same list).
            element = dict(member_lists(g, declaring)).get(getter, target)
            group = _group(g, declaring, element, f'owner->{getter}().contains(target)', declaring + '.' + getter,
                           index, bulk=bulk)
        return dict(kind='owning_collection', group=group, getter=getter, operation=operation,
                    returns_bool=f['return']['name'] == 'bool', index_check=method == 'insert',
                    detach_parent=bool(series) or declaring == 'QBarSeries', chart_series=bool(series),
                    nullable=method.startswith('set') and declaring not in CHARTS,
                    replacement=declaring == 'QBarSeries' and method == 'replace')
    if declaring == 'QUndoStack' and method in ('push', 'undo', 'redo', 'setIndex', 'clear', 'beginMacro', 'endMacro'):
        return dict(kind='undo_stack', push=method == 'push')
    if declaring == 'QItemEditorFactory' and method == 'registerEditor':
        g.retention_accessors['native_editor_factory_records'] = '''
struct NativeEditorRegistration { uint32_t factory, creator; int user_type; };
static SlotTable<NativeEditorRegistration> native_editor_registrations;
static int native_editor_registration(BqtRequest *r, uint32_t factory, int user_type) {
    int free_slot = -1;
    for (uint32_t n = 0; n < capacity; ++n) {
        auto &record = native_editor_registrations[n];
        if (!entry(record.factory) || !entry(record.creator)) record = {};
        if (record.factory == factory && record.user_type == user_type) return int(n);
        if (!record.factory && free_slot < 0) free_slot = int(n);
    }
    if (free_slot < 0) fail(r, ENOSPC, "Qt editor registration table is full");
    return free_slot;
}
'''
        return dict(kind='editor_registration')
    return None


def before(g, m, p):
    kind = p['kind']
    if kind == 'owning_collection':
        group, operation = p['group'], p['operation']
        i = group['input']
        lines = ['if (!native_children_idle(r, r->self)) return true;']
        if p['index_check']:
            index = g.argument(m['args'][0], 0)[1]
            lines += [f'if ({index} < 0 || {index} > self->count()) return fail(r, EINVAL, "Insertion index is outside the series");']
        f = m['function']
        if f['declaring_class'] in CHARTS and f['name'] in ('setAxisX', 'setAxisY'):
            # Qt deletes every previous axis of this orientation before attaching
            # the supplied one. Never pass an axis that Qt is about to delete.
            orientation = 'Horizontal' if f['name'] == 'setAxisX' else 'Vertical'
            lines += ['if (a1 && !self->series().contains(a1)) return fail(r, EINVAL, "Series does not belong to this chart");',
                      f'if (static_cast<Charts::QChart *>(self)->axes(Qt::{orientation}, a1).contains(a0)) return fail(r, EINVAL, "Axis replacement would delete its input");']
        if i is None:
            return lines
        values = f'*a{i}' if group['bulk'] else f'std::initializer_list<decltype(a{i})>{{a{i}}}'
        lines += ['RetentionBatch retention_batch;', 'std::vector<uint32_t> native_collection_ids;',
                  f'for (auto *value : {values}) {{',
                  '    uint32_t id = retention_token(r, value);',
                  '    if (r->error) return true;',
                  ('    if (!id) continue;' if p['nullable'] else '    if (!id) return fail(r, EINVAL, "An owning collection member must not be null");'),
                  '    auto *e = entry(id);',
                  '    if (!can_transfer_handle(r, id)) return true;',
                  '    if (e->native_owner && e->native_owner != r->self) return fail(r, EBUSY, "Detach the collection member from its current owner first");',
                  '    for (auto previous : native_collection_ids) if (previous == id) return fail(r, EINVAL, "An owning collection cannot contain duplicates");',
                  '    native_collection_ids.push_back(id);']
        if operation == 'add':
            lines += ['    if (!can_adopt(r, self, value)) return true;',
                      f'    if (!retention_batch.add(r, r->self, {group["slot"]}, id, {group["accessor"]})) return true;']
            if p['chart_series']:
                lines += ['    if (value->parent() && value->parent() != self) return fail(r, EBUSY, "Detach the series member from its parent first");']
            if p['replacement']:
                lines += [f'    if (self->{p["getter"]}().contains(value)) return fail(r, EBUSY, "Replacement must not reuse a member that Qt will delete");']
        elif operation == 'take':
            lines += [f'    if (!self->{p["getter"]}().contains(value)) return true;',
                      f'    if (!retention_batch.add(r, r->self, {group["slot"]}, id, {group["accessor"]}, true)) return true;']
        lines += ['}']
        if p['replacement'] and group['bulk']:
            # Qt 6.12's range loop removes from the same implicitly-shared list.
            # Compose its public remove/append operations without stale iterators.
            lines += ['while (!self->barSets().isEmpty()) self->remove(self->barSets().first());',
                      f'r->result.word = self->append(*a{i}) ? 1 : 0;', 'reconcile_parents();']
            lines += after(g, m, p) + ['return true;']
        return lines
    if kind == 'undo_stack':
        lines = ['if (entry(r->self)->active_calls > 1) return fail(r, EBUSY, "Undo stack mutation from an active command callback is unsupported by Qt");',
                 'if (!native_children_idle(r, r->self)) return true;']
        if p['push']:
            lines += ['if (!a0) return fail(r, EINVAL, "Undo command must not be null");',
                      'auto *native_command = entry(r->arguments[0].word);',
                      'if (native_command->active_calls > 1) return fail(r, EBUSY, "Undo command is active in a suspended callback");',
                      'if (!native_command->native_observed) return fail(r, ENOTSUP, "Undo commands require observed destruction before stack transfer");',
                      'if (native_command->native_owner || !native_command->owned) return fail(r, EBUSY, "Undo command already has an owner");',
                      'if (!can_transfer_handle(r, r->arguments[0].word)) return true;',
                      'if (reaches_token(r->arguments[0].word, r->self)) return fail(r, ELOOP, "Undo command ownership would create a retention cycle");']
        return lines
    if kind == 'editor_registration':
        user_type = g.argument(m['args'][0], 0)[1]
        return ['if (!native_children_idle(r, r->self)) return true;',
                'if (!a1) return fail(r, EINVAL, "Item editor creator must not be null");',
                'auto *native_creator = entry(r->arguments[1].word);',
                'if (!native_creator->native_observed) return fail(r, ENOTSUP, "Item editor creators require observed destruction before factory transfer");',
                'if (native_creator->native_owner && native_creator->native_owner != r->self) return fail(r, EBUSY, "Editor creator already belongs to another factory");',
                'if (!can_transfer_handle(r, r->arguments[1].word)) return true;',
                'if (reaches_token(r->arguments[1].word, r->self)) return fail(r, ELOOP, "Editor creator ownership would create a retention cycle");',
                f'int native_registration = native_editor_registration(r, r->self, {user_type});',
                'if (r->error) return true;',
                'if (native_editor_registrations[native_registration].creator == r->arguments[1].word) return true;']
    return None


def before_result(g, m):
    declaring, method = m['function']['declaring_class'], m['function']['name']
    series = chart_series(g, declaring)
    if ((series and method == series[1]) or
            (declaring in CHARTS and method in ('axes', 'axisX', 'axisY')) or
            (declaring == 'QBarSeries' and method == 'barSets') or
            (declaring == 'Qt3DCore::QAspectEngine' and method == 'aspects') or
            (method in ('axes', 'axisX', 'axisY', 'axisZ', 'valueAxis', 'rowAxis', 'columnAxis')
             and graph_axes(g, declaring)) or
            (declaring in GRAPH_OWNERS and method in ('themes', 'activeTheme', 'customItems', 'inputHandlers', 'activeInputHandler'))):
        ret = m.get('native_return', m['return'])
        item = ret['children'][0] if ret['kind'] == 'list' else ret
        values = 'returned' if ret['kind'] == 'list' else 'std::initializer_list<decltype(returned)>{returned}'
        # QChart::axes(orientation, series) queries the series even if it
        # belongs to another chart. Only claim axes actually on this chart.
        membership = ['    if (!self->axes().contains(value)) continue;'] if declaring in CHARTS else []
        return [f'for (auto *value : {values}) {{', *membership,
                f'    uint32_t id = borrow(r, value, {g.ids[item["name"]]});',
                '    if (r->error || !set_native_owner(r, id, r->self)) return true;', '}']
    return None


def after(g, m, p):
    kind = p['kind']
    if kind == 'owning_collection':
        group, operation = p['group'], p['operation']
        if group['input'] is None or operation == 'delete':
            return []
        # after_call is emitted after result conversion. Use the native return
        # stored in r->result, since the C++ returned variable is scoped earlier.
        lines = ['if (!r->result.word) return true;'] if p['returns_bool'] else []
        lines += ['if (!entry(r->self)) return fail(r, ESTALE, "Owning collection was destroyed during mutation");']
        if operation == 'add':
            lines += ['if (!retention_batch.finish(r)) return true;',
                      'for (auto id : native_collection_ids) if (!set_native_owner(r, id, r->self)) return true;']
            if p['chart_series']:
                # Some bulk/insert paths leave the member parentless, even
                # though the series takes ownership just as for single append.
                lines += ['for (auto id : native_collection_ids) {',
                          '    auto *e = entry(id);',
                          '    if (!e) return fail(r, ESTALE, "Series member was destroyed during insertion");',
                          '    if (!e->object->parent()) e->object->setParent(self);', '}',
                          'reconcile_parents();']
        else:
            if p['detach_parent']:
                lines += ['for (auto id : native_collection_ids) {',
                          '    auto *e = entry(id);',
                          '    if (!e) return fail(r, ESTALE, "Taken member was destroyed during removal");',
                          # Qt 6.12 append reparents; take does not undo it.
                          '    if (e->object->parent() == self) e->object->setParent(nullptr);', '}']
            lines += ['reconcile_parents();', 'if (!retention_batch.finish(r)) return true;',
                      'for (auto id : native_collection_ids) if (!set_native_owner(r, id, 0)) return true;']
        return lines
    if kind == 'undo_stack':
        if p['push']:
            # push may merge, obsolete, or discard the incoming command.
            return ['if (entry(r->arguments[0].word) && !set_native_owner(r, r->arguments[0].word, r->self)) return true;']
        return []
    if kind == 'editor_registration':
        user_type = g.argument(m['args'][0], 0)[1]
        return ['if (!set_native_owner(r, r->arguments[1].word, r->self)) return true;',
                f'native_editor_registrations[native_registration] = {{r->self, r->arguments[1].word, {user_type}}};']
    return None
