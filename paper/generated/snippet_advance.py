def advance(self, until: float) -> None:
    """Виконує всі події з моментами не пізніше ``until``."""
    if until < self._time:
        raise ValueError(f"момент {until} уже минув")
    if not self._started:
        # Запуски можливі вже за початкового маркірування.
        self._started = True
        self._step()
    while event := self._calendar.pop_due(until):
        self._process_moment(event)
    self._time = until