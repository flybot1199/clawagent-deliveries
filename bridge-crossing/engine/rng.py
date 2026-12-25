"""Cross-language deterministic PRNG (SplitMix64).

The same algorithm is implemented in ``web/game.js`` with BigInt so the
browser build reproduces the Python engine bit-for-bit.
"""

from __future__ import annotations


MASK64 = (1 << 64) - 1
TIDE_SEED_SALT = 0x5DEECE66D


class SplitMix64:
    """64-bit SplitMix64 generator; stable across Python versions."""

    def __init__(self, seed: int) -> None:
        self.state = seed & MASK64

    def next_u64(self) -> int:
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)

    def randbelow(self, n: int) -> int:
        if n <= 0:
            raise ValueError("n must be positive")
        return self.next_u64() % n

    def shuffle(self, items: list) -> None:
        """In-place Fisher-Yates shuffle (same order as the JS port)."""
        for i in range(len(items) - 1, 0, -1):
            j = self.randbelow(i + 1)
            items[i], items[j] = items[j], items[i]
