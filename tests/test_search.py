"""Search/solver integration test: the Snake-Eye opening should combo into a real
extra-deck board, proving the engine + search + eval pipeline end-to-end.

Run: python tests/test_search.py   (or via pytest)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ygosolver.carddb import CardDB
from ygosolver.constants import TYPE_FUSION, TYPE_LINK, TYPE_SYNCHRO, TYPE_XYZ
from ygosolver.deck import Deck
from ygosolver.search import solve

_EXTRA = TYPE_LINK | TYPE_SYNCHRO | TYPE_XYZ | TYPE_FUSION
DECK = Path(__file__).resolve().parent.parent / "decks" / "snake_eye.ydk"
HAND = [9674034, 27260347, 85106525, 14558127, 10045474]  # Ash, Diabellstar, Bonfire, Ash, Imperm


def test_snake_eye_combo_reaches_extra_deck_board():
    db = CardDB()
    deck = Deck.from_ydk(DECK)
    res = solve(db, deck, HAND, max_nodes=400, time_limit=90)
    assert res is not None, "solver returned no line"
    assert res.score > 200, f"combo score too low: {res.score}"
    assert any(m.type & _EXTRA for m in res.board.monsters), \
        "expected at least one extra-deck monster on the end board"


def main() -> int:
    test_snake_eye_combo_reaches_extra_deck_board()
    print("test_search PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
