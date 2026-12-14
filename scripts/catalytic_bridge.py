"""Four-symbol reversible lookup on a caller-owned byte. No model or I/O.

The caller retains both exact source tables. This is a finite classical
calibration. The two or three loan bits are only the mutable workspace of
the algebra, not the memory footprint of the implementation.
"""

from dataclasses import dataclass


@dataclass
class Meter:
    """Executed logical accesses, excluding input validation and the scorer."""

    f_reads: int = 0
    g_reads: int = 0
    loan_reads: int = 0
    loan_writes: int = 0

    def record_toggle(self):
        self.f_reads += 1
        self.loan_reads += 1
        self.loan_writes += 1


def _symbol(value):
    if type(value) is not int or not 0 <= value < 4:
        raise ValueError("expected a two-bit integer")
    return value


def _table(values):
    if type(values) is not tuple or len(values) != 4:
        raise ValueError("expected an immutable four-entry table")
    for value in values:
        _symbol(value)


@dataclass(frozen=True, slots=True)
class Relations:
    """Validated once per source. Neither queries nor answers are stored."""

    f: tuple[int, ...]
    g: tuple[int, ...]

    def __post_init__(self):
        _table(self.f)
        _table(self.g)

    def _f(self, x, meter):
        value = self.f[_symbol(x)]
        meter.f_reads += 1
        return value

    def _g(self, vault, meter):
        value = self.g[_symbol(vault)]
        meter.g_reads += 1
        return value

    def direct(self, x, *, initial=0, meter=None):
        meter = meter if meter is not None else Meter()
        return _symbol(initial) ^ self._g(self._f(x, meter), meter)

    def borrow(self, x, tape, *, width=2, initial=0, meter=None):
        """XOR G(F(x)) into initial. Caller grants exclusive use of one byte.

        For G on two bits, delta is its quadratic coefficient. On three
        bits, replace the quadratic term by a third independent coordinate.
        The resulting affine H satisfies H(d) ^ H(d ^ lift(v)) ^ G(0) = G(v)
        for every d. No clean copy of the initial loan is used for undo.
        """
        _symbol(x)
        _symbol(initial)
        if type(tape) is not bytearray or len(tape) != 1:
            raise ValueError("loan must be one mutable byte")
        if type(width) is not int or width not in (2, 3):
            raise ValueError("loan width must be two or three bits")
        meter = meter if meter is not None else Meter()
        # Charge the complete scan on every call, including the offset.
        offset = self._g(0, meter)
        delta = offset ^ self._g(1, meter) ^ self._g(2, meter) ^ self._g(3, meter)
        if width == 2 and delta:
            raise ValueError("non-affine G requires a three-bit loan")

        def project():
            dirty = tape[0] & ((1 << width) - 1)
            meter.loan_reads += 1
            return self._g(dirty & 3, meter) ^ _correction(dirty, delta)

        result = initial ^ project()
        # Never depend on a working meter for the inverse. In particular,
        # the first post-write accounting operation must be inside the try.
        tape[0] ^= _lift(self.f[x], width)
        try:
            meter.record_toggle()
            return result ^ project() ^ offset
        finally:
            tape[0] ^= _lift(self.f[x], width)
            meter.record_toggle()


def _lift(value, width):
    return value | (4 if width == 3 and value == 3 else 0)


def _correction(dirty, delta):
    quadratic = int((dirty & 3) == 3)
    return delta if (dirty >> 2) ^ quadratic else 0


def relay(f, g, x, tape, *, width=2, initial=0, meter=None):
    """One-shot API. Reuse Relations when projecting multiple delayed queries."""
    return Relations(f, g).borrow(x, tape, width=width, initial=initial, meter=meter)
