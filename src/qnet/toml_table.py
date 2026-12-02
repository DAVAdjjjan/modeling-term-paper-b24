"""Читання полів таблиці TOML з перевіркою типів."""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping
from typing import Any

from qnet.network import NetworkError


class Table:
    """``owner`` — назва елемента мережі для повідомлень про помилки."""

    def __init__(self, data: Mapping[str, Any], owner: str) -> None:
        self._data = data
        self.owner = owner

    def named(self, kind: str) -> Table:
        """Та сама таблиця, власник якої — значення поля ``name``."""
        name = self._data.get("name")
        if not isinstance(name, str) or not name:
            raise NetworkError(f"{kind}: не задано назву")
        return Table(self._data, name)

    def error(self, message: str) -> NetworkError:
        return NetworkError(f"{self.owner}: {message}")

    def allow_only(self, *keys: str) -> None:
        unknown = sorted(set(self._data) - set(keys))
        if unknown:
            raise self.error(f"невідомі параметри {unknown}")

    def require(self, key: str) -> Any:
        if key not in self._data:
            raise self.error(f"не задано {key!r}")
        return self._data[key]

    def text(self, key: str) -> str:
        value = self.require(key)
        if not isinstance(value, str) or not value.strip():
            raise self.error(f"{key} має бути непорожнім рядком")
        return value

    def optional_text(self, key: str) -> str | None:
        return self.text(key) if key in self._data else None

    def choice(self, key: str, options: Collection[str]) -> str:
        value = self._data.get(key)
        if not isinstance(value, str) or value not in options:
            raise self.error(f"невідомий {key} {value!r}, доступні: {sorted(options)}")
        return value

    def number(self, key: str) -> float:
        value = self.require(key)
        if not isinstance(value, int | float) or isinstance(value, bool):
            raise self.error(f"{key} має бути числом")
        return value

    def optional_number(self, key: str) -> float | None:
        return self.number(key) if key in self._data else None

    def optional_integer(self, key: str) -> int | None:
        value = self.optional_number(key)
        if value is not None and not isinstance(value, int):
            raise self.error(f"{key} має бути цілим числом")
        return value

    def count(self, key: str, default: float) -> float:
        """Ціле число або нескінченність, яку записують як "inf"."""
        value = self._data.get(key, default)
        if value in ("inf", math.inf):
            return math.inf
        if not isinstance(value, int) or isinstance(value, bool):
            raise self.error(f'{key} — ціле число або "inf", отримано {value!r}')
        return value

    def table(self, key: str) -> Table:
        value = self.require(key)
        if not isinstance(value, Mapping):
            raise self.error(f"{key} має бути таблицею")
        return Table(value, self.owner)

    def tables(self, key: str) -> list[Table]:
        """Масив таблиць, наприклад ``[[source]]``."""
        items = self._data.get(key, [])
        if not (isinstance(items, list) and all(isinstance(i, Mapping) for i in items)):
            raise self.error(f"{key} має бути масивом таблиць")
        return [Table(item, self.owner) for item in items]
