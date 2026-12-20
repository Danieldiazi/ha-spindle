"""Resolve the effective settings of a config entry.

Setup stores the connection and the authorised accounts in ``entry.data``.
The options flow stores a complete set of behaviour settings in
``entry.options``; when present, it takes precedence. ``accounts`` is never
returned in all-users mode, so that mode stays dynamic.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .const import (
    ALL_RANGES,
    CONF_ACCOUNTS,
    CONF_INTERVAL,
    CONF_MODE,
    CONF_RANGES,
    CONF_THRESHOLD,
    DEFAULT_INTERVAL,
    DEFAULT_RANGES,
    DEFAULT_THRESHOLD,
    MODE_ALL,
    MODE_DEFAULT,
)


@dataclass(frozen=True)
class Settings:
    mode: str
    accounts: tuple[str, ...]
    ranges: tuple[str, ...]
    interval: int
    threshold: int

    def authorises(self, user: str) -> bool:
        """Return whether this entry may fetch data for ``user``."""
        return self.mode == MODE_ALL or user in self.accounts


def resolve(data: Mapping[str, Any], options: Mapping[str, Any]) -> Settings:
    source = options if CONF_MODE in options else data
    mode = source.get(CONF_MODE, MODE_DEFAULT)
    accounts = () if mode == MODE_ALL else tuple(source.get(CONF_ACCOUNTS, ()))
    wanted = set(options.get(CONF_RANGES, DEFAULT_RANGES))
    ranges = tuple(r for r in ALL_RANGES if r in wanted) or DEFAULT_RANGES
    return Settings(
        mode=mode,
        accounts=accounts,
        ranges=ranges,
        interval=int(options.get(CONF_INTERVAL, DEFAULT_INTERVAL)),
        threshold=int(options.get(CONF_THRESHOLD, DEFAULT_THRESHOLD)),
    )


def entry_settings(entry) -> Settings:
    return resolve(entry.data, entry.options)
