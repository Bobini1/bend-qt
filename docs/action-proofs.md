# Qt proof boundary

Bend checks the same Action, Codec and Lifetime definitions that the generator
copies into the package. The proofs cover how an action handles a returned
`Result` and how it passes that result to the next computation
(continuation-passing composition). Integration tests cover native effects,
scheduling and destruction. [Laws](../LAWS.bend) · [Proofs](../PROOF.bend)

## What the laws establish

- **Action.** If acquisition fails, the scope skips the body and cleanup.
  Once the body returns, cleanup runs before the final continuation. Nested
  scopes clean up from the inside out. If the body and cleanup both fail,
  the caller gets the body's error. Scoped cleanup accepts an already stale
  handle (code 116) and preserves other errors. A fatal exit or a body that
  never returns can bypass cleanup. [Action definitions](../generator/templates/action.bend)
- **Codec.** Encoding and decoding preserve scalar words, strings and wide
  words. Sequences keep their order and duplicates. The laws also cover
  optional values, pairs and fixed arrays, including how each decoder handles
  malformed input or a failed element. [Codec definitions](../generator/templates/codec.bend)
- **Lifetime.** Given a handle's ownership, retention and activity flags,
  the policy decides when to leave it alone, delete it, defer cleanup or move
  it. Other laws specify when a future can be consumed, an update committed
  or a cleanup callback run. They cover incubation, paired arrays, field
  updates, RHI cleanup, sampled images, mapped video and converter cleanup.
  [Lifetime definitions](../generator/templates/lifetime.bend)

## Connection to the generated package

The checker compares the packaged definitions with the proof inputs and
checks the generated decision tables against the Lifetime functions. In
`build/qt612/proofs/` it saves the source hashes, the names of the laws,
the BendTT translation and the results for each mutation. A mutation must
type-check and then fail its proof. [Proof checker](../scripts/check-qt-action-proofs.py)

## What is still tested rather than proved

A Lifetime proof assumes the flags it receives are correct. Native code
checks the object's Qt parent, its retained pointers and which thread owns
it. The retention test destroys a parent and checks when deferred
cleanup runs. The signal test checks that a borrowed QObject survives the
handler call. These native tests also exercise generated code, argument
conversion and calls from Qt back into Bend. [Retention fixture](../examples/qt612/retention-parent.bend) · [Signal fixture](../examples/qt612/object-signals.bend)

## Running the checks

From the repository root, run the first command for the proof verdict. After
generating the Qt 6.12 package, run the second to check the packaged source
and the mutations.

```sh
bend PROOF.bend --verdict
python3 scripts/check-qt-action-proofs.py --mutation-checks
```

The native release suite runs the package proof check too. [Maintainer workflow](maintainer-workflow.md)
