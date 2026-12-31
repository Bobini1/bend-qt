# Who owns a factory result?

A Bend scope releases caller-owned results. Borrowed handles expire when
their Qt owner destroys or replaces the object. The `# Ownership:` comment
above a factory in `qt.bend` tells you which rule applies.

## Qt Quick scene graph

Call `Qt.Render.useGuiThread()` before creating the Quick window. Inside
`updatePaintNode`, use `Action.requireSome` to fail with `ENODATA` if the
factory returns `None{}`. The handler returns the node as a `Maybe`.

```bend
def rectangle(window: Qt.QQuickWindow, rect: Qt.QRectF, color: Qt.QColor) -> Qt.Action(Maybe<&2, Qt.QSGNode>):
  do Qt.Action<Maybe<&2, Qt.QSGNode>>:
    +node: Qt.QSGRectangleNode <- Qt.Action.requireSome(
      Qt.QSGRectangleNode, Qt.QQuickWindow.createRectangleNode(window))
    Qt.QSGRectangleNode.setRect(node, rect)
    Qt.QSGRectangleNode.setColor(node, color)
    return Some{Qt.QSGRectangleNode.as_QSGNode(node)}
```

When the handler returns the node, Qt takes ownership and the factory
handle expires. On the next call, use the `oldNode` argument. That view
lasts only for the callback. If the handler fails, the Bend scope releases
the new node. [Complete handler](../scripts/fixtures/render-factory-results.bend)

## Other borrowed handles

- A shared Canvas factory belongs to its `QRhi`. A factory you create keeps
  its `QRhi` alive until you destroy the factory. Its `painter()` and
  `paintDriver()` views expire when it replaces or destroys them.
- Renderer framebuffer and Canvas painter views last for one render callback.
  A private `QQuickFramebufferObject.Renderer` created by Qt stays Qt-owned.
- `QtCoreHelper.QIOPipe` owns both endpoints. Keep the pipe alive while
  using the `QIODevice` handles from `end1()` and `end2()`.
  [Duplex pipe example](../scripts/fixtures/io-pipe.bend)
