def _step(self) -> None:
    """Запускає переходи, доки є що запускати."""
    self._starts_in_step = 0
    while True:
        self._start_candidates()
        self._settle_places()
        if not self._candidates:
            break
    if self._on_step is not None:
        self._on_step(self._time)
    self._deposits.clear()

def _start_candidates(self) -> None:
    while self._candidates:
        obj = self._candidates.pop_random()
        while transition := obj.choose(self._time):
            self._start(obj, transition)