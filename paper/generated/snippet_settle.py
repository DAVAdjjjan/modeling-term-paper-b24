def _settle(self, deposits: Deposits) -> list[Place]:
    """Запити, що не вийшли одразу, стають заблокованими."""
    newly_blocked = []
    for place in deposits:
        name = self._element_by_output.get(place)
        count = self._just_processed(place) if name else 0
        if count > 0:
            self._blocked_attempts[name] += count
            self._checked[place] = deposits[place]
            newly_blocked.append(place)
    return newly_blocked