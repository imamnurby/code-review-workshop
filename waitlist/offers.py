import os
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    student: str
    requested_at: int
    cancelled: bool = False


def offer_candidates(
    entries: Iterable[Entry], *, since: int | None = None
) -> tuple[str, ...]:
    """List active students from earliest to latest, preserving ties."""
    return tuple(
        entry.student
        for entry in sorted(entries, key=lambda entry: entry.requested_at)
        if not entry.cancelled and (since is None or entry.requested_at > since)
    )
