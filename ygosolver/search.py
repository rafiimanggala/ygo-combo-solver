"""Combo solver: replay-based search over the engine.

ygopro-core has no state-clone API, so each search node replays its action prefix
from a fresh duel (the engine is deterministic under DUEL_PSEUDO_SHUFFLE). A
transposition set on the board signature prunes states reached by different orders,
and node/time/depth budgets bound the search. At every frontier the current board is
scored by the eval function; the highest-scoring reachable board wins.

This is the core claim of the design: the SEARCH finds the line; the eval only RANKS
the boards it reaches. Points never pick a move.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from .board import Board, read_board
from .deck import Deck
from .duel import Duel
from .eval import EvalResult, evaluate

DUMMY_OPPONENT = 69247929        # Gene-Warped Warwolf (vanilla, no interaction)
MEANINGFUL = {"summon", "spsummon", "activate", "chain", "target", "option"}


@dataclass
class SolveResult:
    score: int
    actions: list[str]
    board: Board
    eval: EvalResult
    nodes: int
    elapsed: float


def _make_factory(db, deck: Deck, opening_hand, seed):
    opp = Deck.from_codes(main=[DUMMY_OPPONENT] * 10)

    def factory() -> Duel:
        d = Duel(db) if seed is None else Duel(db, seed=seed)
        d.setup_player(0, deck, opening_hand=opening_hand)
        d.setup_player(1, opp)
        d.start()
        return d

    return factory


def _rollout(factory, choices: list[int]):
    duel = factory()
    dec = duel.advance()
    i, acts = 0, []
    while dec is not None:
        if i < len(choices):
            idx = choices[i]
            if idx >= len(dec.options):
                return None                      # line invalidated (options changed)
            opt = dec.options[idx]
            if opt.kind in MEANINGFUL and opt.code:
                acts.append(opt.label())
            duel.respond(opt.response)
            i += 1
            dec = duel.advance()
        else:
            return ("frontier", dec, duel, acts)
    return ("terminal", None, duel, acts)


def solve(db, deck: Deck, opening_hand: list[int], *, weights=None,
          max_nodes: int = 500, max_depth: int = 30, time_limit: float = 30.0,
          seed=None, verbose: bool = False) -> SolveResult | None:
    factory = _make_factory(db, deck, opening_hand, seed)
    seen: set = set()
    stats = {"nodes": 0}
    best: SolveResult | None = None
    t0 = time.time()

    def budget_left() -> bool:
        return stats["nodes"] < max_nodes and (time.time() - t0) < time_limit

    def expand(choices: list[int]):
        nonlocal best
        if not budget_left() or len(choices) > max_depth:
            return
        res = _rollout(factory, choices)
        if res is None:
            return
        kind, dec, duel, acts = res
        stats["nodes"] += 1
        board = read_board(duel)
        sig = board.signature()
        if sig in seen:
            return
        seen.add(sig)
        ev = evaluate(board, weights)
        if best is None or ev.score > best.score:
            best = SolveResult(ev.score, acts, board, ev, stats["nodes"], time.time() - t0)
            if verbose:
                line = " > ".join(acts) if acts else "(start)"
                print(f"  [{stats['nodes']:4d}] best={ev.score:5d}  {line}")
        if kind == "terminal" or dec is None:
            return
        # Explore special summons / activations / chains before normal summons.
        order = sorted(
            (i for i, o in enumerate(dec.options) if o.kind in MEANINGFUL),
            key=lambda i: dec.options[i].kind != "activate",
        )
        for idx in order:
            if not budget_left():
                break
            expand(choices + [idx])

    expand([])
    if best is not None:
        best.nodes = stats["nodes"]
        best.elapsed = time.time() - t0
    return best
