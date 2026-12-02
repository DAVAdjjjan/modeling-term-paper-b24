"""Незалежні зерна генератора випадкових чисел."""

from numpy.random import SeedSequence

WORDS = 4
"""Кількість 32-бітових слів у зерні: зерно має 128 біт."""


def spawn_seeds(seed: int | None, count: int) -> list[int]:
    """``count`` статистично незалежних зерен, породжених із зерна ``seed``."""
    return [
        int.from_bytes(child.generate_state(WORDS).tobytes(), "little")
        for child in SeedSequence(seed).spawn(count)
    ]
