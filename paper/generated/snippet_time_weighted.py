def update(self, time: float, value: float) -> None:
    if time > self.last_change:
        self.area += self.value * (time - self.last_change)
        self.last_change = time
        if self.value > self.maximum:
            self.maximum = self.value
    self.value = value