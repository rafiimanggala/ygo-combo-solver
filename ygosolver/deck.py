"""YDK decklist parsing."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Deck:
    main: list[int] = field(default_factory=list)
    extra: list[int] = field(default_factory=list)
    side: list[int] = field(default_factory=list)

    @classmethod
    def from_ydk(cls, path: Path | str) -> "Deck":
        deck = cls()
        bucket = None
        for raw in Path(path).read_text().splitlines():
            line = raw.strip()
            if not line:
                continue
            low = line.lower()
            if low.startswith("#main"):
                bucket = deck.main
            elif low.startswith("#extra"):
                bucket = deck.extra
            elif low.startswith("!side"):
                bucket = deck.side
            elif line.startswith("#"):
                continue  # comment / "#created by"
            elif line.lstrip("-").isdigit():
                if bucket is None:
                    bucket = deck.main
                bucket.append(int(line))
        return deck

    @classmethod
    def from_codes(cls, main: list[int], extra: list[int] | None = None) -> "Deck":
        return cls(main=list(main), extra=list(extra or []))

    def __str__(self) -> str:
        return f"Deck(main={len(self.main)}, extra={len(self.extra)}, side={len(self.side)})"
