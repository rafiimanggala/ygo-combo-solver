"""Board-state reading via OCG_DuelQueryLocation.

Each card serialises as a stream of TLV records (u16 size, u32 query-id, payload)
terminated by QUERY_END. Empty monster/spell zone slots appear as a bare int16 0.
We parse by record size so unknown query fields are skipped safely.
"""
from __future__ import annotations

import ctypes as C
import struct
from dataclasses import dataclass, field

from . import _core
from .constants import (
    LOCATION_MZONE, LOCATION_SZONE, LOCATION_HAND, LOCATION_GRAVE,
    LOCATION_REMOVED, LOCATION_EXTRA, LOCATION_DECK,
    QUERY_CODE, QUERY_POSITION, QUERY_TYPE, QUERY_LEVEL, QUERY_END,
)
from .messages import Reader

_READ_FLAGS = QUERY_CODE | QUERY_POSITION | QUERY_TYPE | QUERY_LEVEL


@dataclass(frozen=True)
class CardOnBoard:
    code: int
    position: int = 0
    type: int = 0
    level: int = 0


@dataclass
class Board:
    monsters: list[CardOnBoard] = field(default_factory=list)   # player 0 MZONE
    spells: list[CardOnBoard] = field(default_factory=list)     # player 0 SZONE
    hand: list[CardOnBoard] = field(default_factory=list)
    grave: list[CardOnBoard] = field(default_factory=list)
    banished: list[CardOnBoard] = field(default_factory=list)
    extra: list[CardOnBoard] = field(default_factory=list)
    opp_monsters: list[CardOnBoard] = field(default_factory=list)
    opp_spells: list[CardOnBoard] = field(default_factory=list)

    def signature(self) -> tuple:
        """Order-independent canonical key for transposition tables."""
        def key(cards):
            return tuple(sorted((c.code, c.position) for c in cards))
        return (
            key(self.monsters), key(self.spells), key(self.hand),
            key(self.grave), key(self.banished),
            key(self.opp_monsters), key(self.opp_spells),
        )


def _parse_card(r: Reader) -> CardOnBoard:
    info: dict[int, int] = {}
    while True:
        size = r.u16()
        qid = r.u32()
        if qid == QUERY_END:
            break
        payload = r.bytes(size - 4)
        if len(payload) == 4:
            info[qid] = struct.unpack("<I", payload)[0]
        elif len(payload) == 8:
            info[qid] = struct.unpack("<Q", payload)[0]
        elif len(payload) == 1:
            info[qid] = payload[0]
        # records with variable payload (target/overlay/counters) ignored
    return CardOnBoard(
        code=info.get(QUERY_CODE, 0),
        position=info.get(QUERY_POSITION, 0),
        type=info.get(QUERY_TYPE, 0),
        level=info.get(QUERY_LEVEL, 0),
    )


def read_location(duel: C.c_void_p, player: int, loc: int) -> list[CardOnBoard]:
    qi = _core.OCG_QueryInfo(flags=_READ_FLAGS, con=player, loc=loc, seq=0, overlay_seq=0)
    length = C.c_uint32(0)
    ptr = _core.lib.OCG_DuelQueryLocation(duel, C.byref(length), C.byref(qi))
    if not ptr or not length.value:
        return []
    raw = C.string_at(ptr, length.value)
    r = Reader(raw)
    body = r.u32()
    end = r.pos + body
    out: list[CardOnBoard] = []
    while r.pos < end and r.remaining() >= 2:
        peek = struct.unpack_from("<H", raw, r.pos)[0]
        if peek == 0:          # empty M/S zone slot
            r.u16()
            continue
        out.append(_parse_card(r))
    return out


def read_board(duel_obj) -> Board:
    d = duel_obj._duel
    return Board(
        monsters=read_location(d, 0, LOCATION_MZONE),
        spells=read_location(d, 0, LOCATION_SZONE),
        hand=read_location(d, 0, LOCATION_HAND),
        grave=read_location(d, 0, LOCATION_GRAVE),
        banished=read_location(d, 0, LOCATION_REMOVED),
        extra=read_location(d, 0, LOCATION_EXTRA),
        opp_monsters=read_location(d, 1, LOCATION_MZONE),
        opp_spells=read_location(d, 1, LOCATION_SZONE),
    )
