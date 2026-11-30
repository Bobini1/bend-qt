def Internal.F64.magnitude(positive: Bool, bits: U32) -> U32:
  match positive:
    case True{}: bits
    case False{}: U32.sub(0, bits)

def Internal.F64.fromSignedBits(zero: Bool, +bits: U32) -> F64:
  match zero:
    case True{}: F64{0, 0}
    case False{}:
      +sign = U32.and(bits, 2147483648)
      +magnitude = Internal.F64.magnitude(U32.is_zero(sign), bits)
      +exponent = U32.from_nat(U32.log2(magnitude))
      # Align the implicit leading one at bit 31, then split the fraction.
      +aligned = U32.shln(magnitude, U32.to_nat(U32.sub(31, exponent)))
      high = U32.or(sign, U32.shln(U32.add(exponent, 1023), 20n))
      F64{U32.shln(aligned, 21n), U32.or(high, U32.and(U32.shrn(aligned, 11n), 1048575))}

# Every signed 32-bit integer fits exactly in a binary64 significand.
def F64.fromInt32(value: Int32) -> F64:
  +bits = Int32.word(value)
  Internal.F64.fromSignedBits(U32.is_zero(bits), bits)
