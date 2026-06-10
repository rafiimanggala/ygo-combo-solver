"""Card database access + the OCG_DataReader callback.

Reads EDOPro's cards.cdb (ygopro schema) and converts a row into the engine's
OCG_CardData, applying the standard ygopro packing rules:
  * level column packs pendulum scales in the high bytes
    (lscale = bits 24-31, rscale = bits 16-23, level/rank/link-rating = low byte)
  * for LINK monsters the `def` column stores the link-marker bitfield, not defence
  * setcode is a 64-bit value holding up to four 16-bit archetype setcodes
"""
from __future__ import annotations

import ctypes as C
import sqlite3
from pathlib import Path

from . import _core
from .constants import TYPE_LINK

_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CDB = _ROOT / "vendor" / "BabelCDB" / "cards.cdb"

_U64 = 0xFFFFFFFFFFFFFFFF


class CardDB:
    def __init__(self, path: Path | str = DEFAULT_CDB):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"card database not found: {self.path}")
        self._con = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)
        self._con.row_factory = sqlite3.Row
        self._row_cache: dict[int, sqlite3.Row | None] = {}
        self._name_cache: dict[int, str] = {}
        # Keep setcode arrays alive for the engine's lifetime (it reads them lazily).
        self._setcode_keepalive: dict[int, C.Array] = {}

    def row(self, code: int) -> sqlite3.Row | None:
        if code not in self._row_cache:
            cur = self._con.execute(
                "SELECT d.*, t.name FROM datas d LEFT JOIN texts t ON d.id=t.id WHERE d.id=?",
                (code,),
            )
            self._row_cache[code] = cur.fetchone()
        return self._row_cache[code]

    def name(self, code: int) -> str:
        if code not in self._name_cache:
            r = self.row(code)
            self._name_cache[code] = (r["name"] if r and r["name"] else f"#{code}")
        return self._name_cache[code]

    def exists(self, code: int) -> bool:
        return self.row(code) is not None

    def search(self, name_like: str, limit: int = 25) -> list[tuple[int, str]]:
        cur = self._con.execute(
            "SELECT d.id, t.name FROM datas d JOIN texts t ON d.id=t.id "
            "WHERE t.name LIKE ? ORDER BY t.name LIMIT ?",
            (f"%{name_like}%", limit),
        )
        return [(r["id"], r["name"]) for r in cur.fetchall()]

    def _setcodes_array(self, code: int, packed: int) -> C.Array:
        if code in self._setcode_keepalive:
            return self._setcode_keepalive[code]
        codes = [(packed >> shift) & 0xFFFF for shift in (0, 16, 32, 48)]
        codes = [c for c in codes if c != 0]
        arr = (C.c_uint16 * (len(codes) + 1))(*codes, 0)  # null-terminated
        self._setcode_keepalive[code] = arr
        return arr

    def fill(self, code: int, data: _core.OCG_CardData) -> None:
        """Populate an OCG_CardData struct in place (the data-reader callback body)."""
        C.memset(C.byref(data), 0, C.sizeof(_core.OCG_CardData))
        r = self.row(code)
        if r is None:
            return  # leave zeroed; engine treats code 0 / empty as nonexistent
        level_col = int(r["level"]) & _U64
        data.code = code
        data.alias = int(r["alias"]) & 0xFFFFFFFF
        arr = self._setcodes_array(code, int(r["setcode"]) & _U64)
        data.setcodes = C.cast(arr, C.POINTER(C.c_uint16))
        ctype = int(r["type"]) & 0xFFFFFFFF
        data.type = ctype
        data.level = level_col & 0xFF
        data.lscale = (level_col >> 24) & 0xFF
        data.rscale = (level_col >> 16) & 0xFF
        data.attribute = int(r["attribute"]) & 0xFFFFFFFF
        data.race = int(r["race"]) & _U64
        data.attack = int(r["atk"])
        if ctype & TYPE_LINK:
            data.defense = 0
            data.link_marker = int(r["def"]) & 0xFFFFFFFF
        else:
            data.defense = int(r["def"])
            data.link_marker = 0
