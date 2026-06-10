"""High-level duel driver over libocgcore.

Wraps the OCG_* C API into a controllable simulator:
  * wires the card-data and script readers,
  * preloads the global Lua library scripts,
  * registers decks (with optional fixed opening hand),
  * drives the process loop, surfacing each decision point as a `Decision`.

Wire formats are per the reverse-engineered protocol spec (see docs). loc_info is
10 bytes: u8 controler, u8 location, u32 sequence, u32 position (duel.cpp:167-172).
"""
from __future__ import annotations

import ctypes as C
from dataclasses import dataclass, field
from pathlib import Path

from . import _core
from .carddb import CardDB
from .constants import (
    DUEL_MODE_MR5, DUEL_TCG_SEGOC_NONPUBLIC, DUEL_TCG_SEGOC_FIRSTTRIGGER,
    DUEL_TCG_FAST_EFFECT_IGNITION, DUEL_PSEUDO_SHUFFLE,
    LOCATION_DECK, LOCATION_EXTRA,
    MSG_NAMES, MSG_RETRY, MSG_SELECT_IDLECMD, MSG_SELECT_BATTLECMD,
    MSG_SELECT_CHAIN, MSG_SELECT_CARD, MSG_SELECT_UNSELECT_CARD,
    MSG_SELECT_PLACE, MSG_SELECT_DISFIELD, MSG_SELECT_POSITION,
    MSG_SELECT_EFFECTYN, MSG_SELECT_YESNO, MSG_SELECT_OPTION,
    MSG_SELECT_TRIBUTE, MSG_SELECT_SUM, MSG_SELECT_COUNTER, MSG_SORT_CARD,
    MSG_ANNOUNCE_RACE, MSG_ANNOUNCE_ATTRIB, MSG_ANNOUNCE_CARD,
    MSG_ANNOUNCE_NUMBER, MSG_ROCK_PAPER_SCISSORS,
    LOCATION_MZONE, LOCATION_SZONE,
    POS_FACEUP_ATTACK,
)
from .deck import Deck
from .messages import Reader, Writer

_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = _ROOT / "vendor" / "CardScripts"
PRELOAD_SCRIPTS = ("constant.lua", "utility.lua")

TCG_FLAGS = (
    DUEL_MODE_MR5
    | DUEL_TCG_SEGOC_NONPUBLIC
    | DUEL_TCG_SEGOC_FIRSTTRIGGER
    | DUEL_TCG_FAST_EFFECT_IGNITION
)

# Idle-command response types (playerop.cpp:142-156)
IDLE_SUMMON, IDLE_SPSUMMON, IDLE_REPOS, IDLE_MSET, IDLE_SSET, IDLE_ACTIVATE = range(6)
IDLE_TO_BP, IDLE_TO_EP, IDLE_SHUFFLE = 6, 7, 8


class DuelError(RuntimeError):
    pass


@dataclass
class Option:
    """One branchable choice at a decision point."""
    kind: str                  # 'summon'|'spsummon'|'activate'|'set'|'mset'|'repos'|'chain'|'to_bp'|'to_ep'|'end'|'decline'
    code: int = 0              # card code (0 if N/A)
    name: str = ""
    index: int = 0             # index into the underlying engine list
    response: bytes = b""      # exact bytes to OCG_DuelSetResponse
    desc: int = 0              # effect description (activate)

    def label(self) -> str:
        base = {
            "summon": "Normal Summon", "spsummon": "Special Summon", "activate": "Activate",
            "set": "Set S/T", "mset": "Set Monster", "repos": "Reposition",
            "chain": "Chain", "to_bp": "Enter Battle", "to_ep": "End Phase",
            "end": "End Phase", "decline": "Decline", "target": "Choose",
            "option": "Option",
        }.get(self.kind, self.kind)
        return f"{base}: {self.name}" if self.code else base


@dataclass
class Decision:
    msg: int
    player: int
    options: list[Option] = field(default_factory=list)
    branchable: bool = True
    raw: bytes = b""

    @property
    def msg_name(self) -> str:
        return MSG_NAMES.get(self.msg, f"MSG_{self.msg}")


class Duel:
    def __init__(self, db: CardDB | None = None, scripts_dir: Path = SCRIPTS,
                 flags: int = TCG_FLAGS, deterministic: bool = True,
                 seed: tuple[int, int, int, int] = (0x1A2B3C4D, 0x5E6F7081, 0x90A1B2C3, 0xD4E5F607)):
        self.db = db or CardDB()
        self.scripts = Path(scripts_dir)
        self.flags = flags | (DUEL_PSEUDO_SHUFFLE if deterministic else 0)
        self.seed = seed
        self._duel = C.c_void_p(0)
        self._keepalive: list = []   # CFUNCTYPE callbacks must outlive the duel
        self._script_cache: dict[str, bytes] = {}
        self._started = False
        self._create()

    # --- callbacks -----------------------------------------------------------
    def _card_reader(self):
        db = self.db

        def reader(payload, code, data_ptr):
            db.fill(code, data_ptr[0])

        cb = _core.OCG_DataReader(reader)
        self._keepalive.append(cb)
        return cb

    def _script_reader(self):
        def reader(payload, duel, name_bytes):
            name = name_bytes.decode("utf-8", "replace")
            content = self._read_script(name)
            if content is None:
                return 0
            return _core.lib.OCG_LoadScript(self._duel, content, len(content), name_bytes)

        cb = _core.OCG_ScriptReader(reader)
        self._keepalive.append(cb)
        return cb

    def _log_handler(self):
        def handler(payload, msg, mtype):
            text = msg.decode("utf-8", "replace") if msg else ""
            if mtype == 0:  # OCG_LOG_TYPE_ERROR
                self._log_errors.append(text)

        cb = _core.OCG_LogHandler(handler)
        self._keepalive.append(cb)
        return cb

    def _read_script(self, name: str) -> bytes | None:
        if name in self._script_cache:
            return self._script_cache[name]
        for cand in (self.scripts / "official" / name, self.scripts / name):
            if cand.exists():
                data = cand.read_bytes()
                self._script_cache[name] = data
                return data
        return None

    # --- setup ---------------------------------------------------------------
    def _create(self):
        self._log_errors: list[str] = []
        opts = _core.OCG_DuelOptions()
        for i, s in enumerate(self.seed):
            opts.seed[i] = s
        opts.flags = self.flags
        for team in (opts.team1, opts.team2):
            team.startingLP = 8000
            team.startingDrawCount = 5
            team.drawCountPerTurn = 1
        opts.cardReader = self._card_reader()
        opts.scriptReader = self._script_reader()
        opts.logHandler = self._log_handler()
        opts.cardReaderDone = _core.OCG_DataReaderDone(0)
        opts.enableUnsafeLibraries = 0

        rc = _core.lib.OCG_CreateDuel(C.byref(self._duel), C.byref(opts))
        if rc != _core.OCG_DUEL_CREATION_SUCCESS:
            raise DuelError(f"OCG_CreateDuel failed: status {rc}")
        # Global library scripts must be loaded before any card is registered.
        for s in PRELOAD_SCRIPTS:
            content = self._read_script(s)
            if content is None:
                raise DuelError(f"missing preload script {s}")
            if _core.lib.OCG_LoadScript(self._duel, content, len(content), s.encode()) != 1:
                raise DuelError(f"failed to load preload script {s}: {self._log_errors}")

    def _add_card(self, code: int, player: int, loc: int, seq: int = 0, pos: int = 0):
        info = _core.OCG_NewCardInfo()
        info.team = player
        info.duelist = 0
        info.code = code
        info.con = player
        info.loc = loc
        info.seq = seq
        info.pos = pos
        _core.lib.OCG_DuelNewCard(self._duel, C.byref(info))

    def setup_player(self, player: int, deck: Deck, opening_hand: list[int] | None = None):
        main = list(deck.main)
        if opening_hand:
            rest = main.copy()
            for c in opening_hand:
                rest.remove(c)              # raises if hand card not in deck -> good guard
            order = rest + opening_hand     # hand added last => top of deck => drawn first
        else:
            order = main
        for code in order:
            self._add_card(code, player, LOCATION_DECK, seq=0)
        for code in deck.extra:
            self._add_card(code, player, LOCATION_EXTRA, seq=0)

    def start(self):
        _core.lib.OCG_StartDuel(self._duel)
        self._started = True

    # --- process loop --------------------------------------------------------
    def _process_once(self) -> tuple[int, list[tuple[int, bytes]]]:
        status = _core.lib.OCG_DuelProcess(self._duel)
        length = C.c_uint32(0)
        ptr = _core.lib.OCG_DuelGetMessage(self._duel, C.byref(length))
        msgs: list[tuple[int, bytes]] = []
        if ptr and length.value:
            raw = C.string_at(ptr, length.value)
            r = Reader(raw)
            while r.remaining() >= 4:
                size = r.u32()
                body = r.bytes(size)
                if body:
                    msgs.append((body[0], body[1:]))
        return status, msgs

    def advance(self) -> Decision | None:
        """Run until the next *branchable* decision. Auto-handles mechanical
        sub-decisions (targets, placement, yes/no, ...) with a default policy.
        Returns None when the duel ends."""
        while True:
            status, msgs = self._process_once()
            if msgs and msgs[-1][0] == MSG_RETRY:
                raise DuelError("engine returned MSG_RETRY (invalid prior response)")
            if status == _core.OCG_DUEL_STATUS_END:
                return None
            if status == _core.OCG_DUEL_STATUS_AWAITING:
                mtype, payload = msgs[-1]
                decision = self._parse_decision(mtype, payload)
                if decision.branchable and decision.options:
                    # Auto-pass chain windows that offer nothing but "decline"
                    # (no real combo branch there) to keep the search tree lean.
                    if mtype == MSG_SELECT_CHAIN and not any(
                        o.kind == "chain" for o in decision.options
                    ):
                        self.respond(decision.options[0].response)
                        continue
                    return decision
                self.respond(self._default_response(mtype, payload))
            # CONTINUE: keep processing.

    def respond(self, data: bytes):
        buf = (C.c_ubyte * len(data)).from_buffer_copy(data)
        _core.lib.OCG_DuelSetResponse(self._duel, buf, len(data))

    # --- decision parsing ----------------------------------------------------
    def _parse_decision(self, mtype: int, payload: bytes) -> Decision:
        if mtype == MSG_SELECT_IDLECMD:
            return self._parse_idlecmd(payload)
        if mtype == MSG_SELECT_CHAIN:
            return self._parse_chain(payload)
        if mtype == MSG_SELECT_CARD:
            d = self._parse_select_card(payload)
            if d is not None:
                return d
        if mtype == MSG_SELECT_OPTION:
            return self._parse_option(payload)
        # Not branched -> auto-handled by default policy.
        r = Reader(payload)
        player = r.u8() if payload else 0
        return Decision(msg=mtype, player=player, options=[], branchable=False, raw=payload)

    def _parse_select_card(self, payload: bytes) -> Decision | None:
        """Branch single-card selections (pick one of several / optional one).
        Multi-card selections fall through to the default policy."""
        r = Reader(payload)
        player = r.u8()
        cancelable = r.u8()
        mn = r.u32()
        mx = r.u32()
        count = r.u32()
        if not (mx == 1 and mn <= 1 and count > 1):
            return None                      # not a single-choice: let default handle
        opts: list[Option] = []
        for i in range(count):
            code = r.u32()
            r.u8(); r.u8(); r.u32(); r.u32()              # loc_info
            opts.append(Option(kind="target", code=code, name=self.db.name(code),
                               index=i, response=self._resp_cards([i])))
        if mn == 0:
            opts.append(Option(kind="decline", name="(none)",
                               response=self._resp_cards([])))
        return Decision(msg=MSG_SELECT_CARD, player=player, options=opts, raw=payload)

    def _parse_option(self, payload: bytes) -> Decision:
        r = Reader(payload)
        player = r.u8()
        count = r.u8()
        opts = [Option(kind="option", name=f"option {i}", index=i,
                      response=Writer().i32(i).value()) for i in range(count)]
        return Decision(msg=MSG_SELECT_OPTION, player=player, options=opts,
                        branchable=count > 1, raw=payload)

    def _parse_idlecmd(self, payload: bytes) -> Decision:
        r = Reader(payload)
        player = r.u8()
        opts: list[Option] = []

        def read_simple_list(kind: str, cmd: int, seq_u8: bool = False, activate: bool = False):
            count = r.u32()
            for i in range(count):
                code = r.u32()
                con = r.u8()
                loc = r.u8()
                seq = r.u8() if seq_u8 else r.u32()
                desc = r.u64() if activate else 0
                if activate:
                    r.u8()  # client_mode
                resp = Writer().i32((i << 16) | cmd).value()
                opts.append(Option(kind=kind, code=code, name=self.db.name(code),
                                   index=i, response=resp, desc=desc))

        read_simple_list("summon", IDLE_SUMMON)
        read_simple_list("spsummon", IDLE_SPSUMMON)
        read_simple_list("repos", IDLE_REPOS, seq_u8=True)
        read_simple_list("mset", IDLE_MSET)
        read_simple_list("set", IDLE_SSET)
        read_simple_list("activate", IDLE_ACTIVATE, activate=True)
        to_bp = r.u8()
        to_ep = r.u8()
        r.u8()  # can_shuffle
        if to_bp:
            opts.append(Option(kind="to_bp", response=Writer().i32(IDLE_TO_BP).value()))
        if to_ep:
            opts.append(Option(kind="end", name="End Phase",
                               response=Writer().i32(IDLE_TO_EP).value()))
        return Decision(msg=MSG_SELECT_IDLECMD, player=player, options=opts, raw=payload)

    def _parse_chain(self, payload: bytes) -> Decision:
        r = Reader(payload)
        player = r.u8()
        r.u8()   # spe_count
        forced = r.u8()
        r.u32()  # hint_timing
        r.u32()  # other_hint_timing
        count = r.u32()
        opts: list[Option] = []
        for i in range(count):
            code = r.u32()
            r.u8(); r.u8(); r.u32(); r.u32()   # loc_info (10 bytes)
            desc = r.u64()
            r.u8()                              # client_mode
            opts.append(Option(kind="chain", code=code, name=self.db.name(code),
                               index=i, response=Writer().i32(i).value(), desc=desc))
        if not forced:
            opts.append(Option(kind="decline", name="No response",
                               response=Writer().i32(-1).value()))
        return Decision(msg=MSG_SELECT_CHAIN, player=player, options=opts, raw=payload)

    def count(self, player: int, location: int) -> int:
        return _core.lib.OCG_DuelQueryCount(self._duel, player, location)

    # --- default (auto) responses for mechanical sub-decisions ---------------
    @staticmethod
    def _resp_cards(indices: list[int]) -> bytes:
        w = Writer().i32(0).u32(len(indices))   # type 0 = uint32 index list
        for i in indices:
            w.u32(i)
        return w.value()

    def _default_response(self, mtype: int, payload: bytes) -> bytes:
        r = Reader(payload)
        if mtype in (MSG_SELECT_EFFECTYN, MSG_SELECT_YESNO):
            return Writer().i32(1).value()                     # yes (use effects)
        if mtype == MSG_SELECT_OPTION:
            return Writer().i32(0).value()                     # first option
        if mtype == MSG_SELECT_CARD:
            r.u8(); r.u8()                                     # player, cancelable
            mn = r.u32(); r.u32()                              # min, max
            return self._resp_cards(list(range(mn)))           # pick first `min`
        if mtype == MSG_SELECT_UNSELECT_CARD:
            r.u8(); finishable = r.u8(); r.u8()
            if finishable:
                return Writer().i32(-1).value()                # finish
            return Writer().i32(1).i32(0).value()              # select first selectable
        if mtype in (MSG_SELECT_PLACE, MSG_SELECT_DISFIELD):
            player = r.u8(); count = r.u8(); flag = r.u32()
            avail: list[tuple[int, int]] = []
            for s in range(7):
                if not (flag >> s) & 1:
                    avail.append((LOCATION_MZONE, s))
            for s in range(8):
                if not (flag >> (s + 8)) & 1:
                    avail.append((LOCATION_SZONE, s))
            w = Writer()
            for loc, seq in avail[:count]:
                w.u8(player).u8(loc).u8(seq)
            return w.value()
        if mtype == MSG_SELECT_POSITION:
            r.u8(); r.u32(); positions = r.u8()
            for bit in (POS_FACEUP_ATTACK, 0x4, 0x2, 0x8):     # prefer face-up attack
                if positions & bit:
                    return Writer().i32(bit).value()
            return Writer().i32(positions & -positions).value()
        if mtype == MSG_SELECT_TRIBUTE:
            r.u8(); r.u8(); mn = r.u32(); r.u32(); count = r.u32()
            chosen, total = [], 0
            for i in range(count):
                r.u32(); r.u8(); r.u8(); r.u32(); rp = r.u8()
                if total < mn:
                    chosen.append(i); total += rp
            return self._resp_cards(chosen)
        if mtype == MSG_SELECT_COUNTER:
            r.u8(); r.u16(); need = r.u16(); n = r.u32()
            cur = []
            for _ in range(n):
                r.u32(); r.u8(); r.u8(); r.u8(); cur.append(r.u16())
            w = Writer()
            for c in cur:
                take = min(c, need); need -= take
                w.i16(take)
            return w.value()
        if mtype == MSG_SORT_CARD:
            return b"\xff"                                     # int8 -1: do not sort
        if mtype == MSG_ANNOUNCE_RACE:
            r.u8(); count = r.u8(); avail = r.u64()
            return Writer().u64(self._lowest_bits(avail, count)).value()
        if mtype == MSG_ANNOUNCE_ATTRIB:
            r.u8(); count = r.u8(); avail = r.u32()
            return Writer().u32(self._lowest_bits(avail, count)).value()
        if mtype == MSG_ANNOUNCE_NUMBER:
            return Writer().i32(0).value()
        if mtype == MSG_ROCK_PAPER_SCISSORS:
            return Writer().i32(1).value()
        if mtype == MSG_SELECT_BATTLECMD:
            return Writer().i32(3).value()                     # end phase
        if mtype == MSG_SELECT_SUM:
            return self._default_sum(payload)
        raise DuelError(f"no default response for {MSG_NAMES.get(mtype, mtype)}")

    @staticmethod
    def _lowest_bits(mask: int, count: int) -> int:
        out, taken = 0, 0
        b = 0
        while taken < count and b < 64:
            if (mask >> b) & 1:
                out |= 1 << b; taken += 1
            b += 1
        return out

    def _default_sum(self, payload: bytes) -> bytes:
        import itertools
        r = Reader(payload)
        r.u8(); r.u8(); acc = r.u32(); mn = r.u32(); mx = r.u32()
        must_n = r.u32(); must_total = 0
        for _ in range(must_n):
            r.u32(); r.u8(); r.u8(); r.u32(); r.u32(); sp = r.u32()
            must_total += sp & 0xFFFF
        n = r.u32(); ops = []
        for _ in range(n):
            r.u32(); r.u8(); r.u8(); r.u32(); r.u32(); sp = r.u32()
            ops.append((sp & 0xFFFF, (sp >> 16) & 0xFFFF))
        target = acc - must_total
        hi = mx if mx else n
        for size in range(max(mn, 0), hi + 1):
            for combo in itertools.combinations(range(n), size):
                for use_hi in (False, True):
                    s = sum(ops[i][1 if use_hi else 0] for i in combo)
                    if s == target:
                        return self._resp_cards(list(combo))
        raise DuelError("could not satisfy SELECT_SUM with default policy")

    def __del__(self):
        try:
            if self._duel:
                _core.lib.OCG_DestroyDuel(self._duel)
        except Exception:
            pass
