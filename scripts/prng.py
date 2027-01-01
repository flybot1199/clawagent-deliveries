"""Deterministic PRNG shared by the Python reference engine.

mulberry32 is a tiny 32-bit PRNG; the same algorithm is implemented in
deepspace-guard/web-export/prng.js and deepspace-guard/scripts/prng.gd so that
Python, Node and Godot produce identical bullet patterns for the same seed.

Canonical JS reference (variant used verbatim by all three implementations):
    a = a + 0x6D2B79F5 | 0
    t = Math.imul(a ^ a >>> 15, 1 | a)
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t
    return ((t ^ t >>> 14) >>> 0) / 4294967296
"""

MASK32 = 0xFFFFFFFF
UINT32_RANGE = 4294967296.0


def _imul(a, b):
    """Emulate JavaScript Math.imul (low 32 bits of a signed product)."""
    a &= MASK32
    b &= MASK32
    return (a * b) & MASK32


class Mulberry32:
    def __init__(self, seed):
        self.state = int(seed) & MASK32

    def next_float(self):
        self.state = (self.state + 0x6D2B79F5) & MASK32
        a = self.state
        t = _imul(a ^ (a >> 15), 1 | a)
        t = (((t + _imul(t ^ (t >> 7), 61 | t)) & MASK32) ^ t) & MASK32
        return ((t ^ (t >> 14)) & MASK32) / UINT32_RANGE
