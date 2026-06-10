"""Command-line interface for the combo solver.

    python -m ygosolver solve decks/snake_eye.ydk --hand "Snake-Eye Ash,Snake-Eyes Diabellstar,Bonfire,Ash Blossom & Joyous Spring,Infinite Impermanence"
    python -m ygosolver search "Snake-Eye"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .carddb import CardDB
from .constants import POS_FACEDOWN
from .deck import Deck
from .search import solve


def _resolve_hand(db: CardDB, spec: str) -> list[int]:
    codes: list[int] = []
    for token in spec.split(","):
        token = token.strip()
        if not token:
            continue
        if token.isdigit():
            codes.append(int(token))
        else:
            hits = db.search(token, limit=1)
            if not hits:
                sys.exit(f"card not found: {token!r}")
            codes.append(hits[0][0])
    return codes


def _pos(p: int) -> str:
    return "set" if p & POS_FACEDOWN else "atk" if p & 1 else "def"


def cmd_solve(args: argparse.Namespace) -> int:
    db = CardDB()
    deck = Deck.from_ydk(args.deck)
    hand = _resolve_hand(db, args.hand)
    print(f"deck: {deck}")
    print("hand: " + ", ".join(db.name(c) for c in hand))
    print(f"searching (<= {args.nodes} nodes / {args.time:.0f}s)...\n")

    res = solve(db, deck, hand, max_nodes=args.nodes, time_limit=args.time,
                max_depth=args.depth, verbose=args.verbose)
    if res is None:
        print("no line found")
        return 1

    print("\n=== BEST LINE ===")
    for i, step in enumerate(res.actions, 1):
        print(f"  {i:2d}. {step}")
    if not res.actions:
        print("  (no actions improved the opening board)")
    print("\n=== END BOARD ===")
    print("  monsters:", ", ".join(f"{db.name(c.code)} ({_pos(c.position)})"
                                    for c in res.board.monsters) or "(none)")
    print("  backrow :", ", ".join(db.name(c.code) for c in res.board.spells) or "(none)")
    print("  hand    :", ", ".join(db.name(c.code) for c in res.board.hand) or "(none)")
    print(f"\n  {res.eval}")
    print(f"  explored {res.nodes} states in {res.elapsed:.1f}s")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    db = CardDB()
    for code, name in db.search(args.query, limit=args.limit):
        print(f"{code:>10}  {name}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ygosolver", description="Yu-Gi-Oh combo solver over ygopro-core")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("solve", help="find the best combo line for a deck + opening hand")
    s.add_argument("deck", help="path to a .ydk decklist")
    s.add_argument("--hand", required=True, help="comma-separated passcodes or card names (the 5-card opening hand)")
    s.add_argument("--nodes", type=int, default=2000, help="max search states (default 2000)")
    s.add_argument("--time", type=float, default=60.0, help="time budget seconds (default 60)")
    s.add_argument("--depth", type=int, default=40, help="max actions per line (default 40)")
    s.add_argument("--verbose", action="store_true", help="print each new best line as found")
    s.set_defaults(func=cmd_solve)

    q = sub.add_parser("search", help="look up card passcodes by name")
    q.add_argument("query")
    q.add_argument("--limit", type=int, default=25)
    q.set_defaults(func=cmd_search)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
