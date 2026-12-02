def choose(self, time: float) -> Transition | None:
    """Найвищий пріоритет, серед рівних — випадковий вибір за b."""
    enabled = [t for t in self.transitions if t.enabled(time)]
    if not enabled:
        return None
    top = max(t.priority for t in enabled)
    candidates = [t for t in enabled if t.priority == top]
    if len(candidates) == 1:
        return candidates[0]
    weights = [t.probability for t in candidates]
    return self.rng.choices(candidates, weights=weights)[0]