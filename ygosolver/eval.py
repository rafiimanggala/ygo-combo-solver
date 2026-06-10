"""End-board evaluation -- the heuristic "points" function.

This is where a scoring system legitimately lives: NOT to find a combo line (that
is a search problem), but to RANK the resulting board once the search has reached
it, exactly like a chess evaluation function ranks a position. Tune the weights.

Signal design:
  * board presence (monsters / backrow)            -- generic
  * extra-deck monsters on field                   -- proxy for "I comboed into a board"
  * curated disruptor/negate bonuses by passcode   -- the specific high-value pieces
  * resources left in hand                          -- ability to play through disruption
"""
from __future__ import annotations

from dataclasses import dataclass

from .board import Board
from .constants import TYPE_LINK, TYPE_SYNCHRO, TYPE_XYZ, TYPE_FUSION

_EXTRA_DECK = TYPE_LINK | TYPE_SYNCHRO | TYPE_XYZ | TYPE_FUSION

# A small curated table of strong end-board pieces (omni-negates / disruptors).
# Extend this per archetype; it is the "domain knowledge" layer of the eval.
NEGATE_BONUS: dict[int, int] = {
    9674034: 40,    # Snake-Eye Ash (recursion/extender on board)
    48452496: 220,  # Snake-Eyes Flamberge Dragon (key payoff)
    58071334: 200,  # Snake-Eyes Doomed Dragon
    27548199: 260,  # Apollousa, Bow of the Goddess (multi-negate)
    65741786: 150,  # S:P Little Knight (banish disruption)
    65198065: 90,   # I:P Masquerena
}

DEFAULT = dict(
    monster=100, extra_monster=60, backrow=40, hand=6, opp_penalty=15,
)


@dataclass
class EvalResult:
    score: int
    breakdown: dict[str, int]

    def __str__(self) -> str:
        parts = ", ".join(f"{k}={v}" for k, v in self.breakdown.items() if v)
        return f"score={self.score} ({parts})"


def evaluate(board: Board, weights: dict | None = None) -> EvalResult:
    w = {**DEFAULT, **(weights or {})}
    bd: dict[str, int] = {}

    bd["monsters"] = len(board.monsters) * w["monster"]
    bd["extra_deck"] = sum(w["extra_monster"] for m in board.monsters if m.type & _EXTRA_DECK)
    bd["negates"] = sum(NEGATE_BONUS.get(m.code, 0) for m in board.monsters)
    bd["negates_st"] = sum(NEGATE_BONUS.get(s.code, 0) for s in board.spells)
    bd["backrow"] = len(board.spells) * w["backrow"]
    bd["hand"] = len(board.hand) * w["hand"]
    # opponent already having a board (on our turn) is bad -> small penalty
    bd["opp"] = -(len(board.opp_monsters) + len(board.opp_spells)) * w["opp_penalty"]

    score = sum(bd.values())
    return EvalResult(score=score, breakdown=bd)
