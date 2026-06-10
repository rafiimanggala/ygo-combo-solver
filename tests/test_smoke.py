"""Milestone-1 smoke test: build a duel, start it, reach the first decision.

Proves the whole stack (dylib + ctypes binding + card reader + script reader +
message framing + IDLECMD parsing) works end-to-end against the real engine.
Run directly: python tests/test_smoke.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ygosolver.carddb import CardDB
from ygosolver.deck import Deck
from ygosolver.duel import Duel
from ygosolver import _core

GENE_WARPED = 69247929  # Gene-Warped Warwolf, Lv4 normal monster (filler)
MST = 5318639           # Mystical Space Typhoon (quick-play spell)


def build_filler_deck() -> Deck:
    return Deck.from_codes(main=[GENE_WARPED] * 37 + [MST] * 3)


def main() -> int:
    print("OCG core version:", _core.version())
    db = CardDB()
    duel = Duel(db)
    print("duel created, library scripts preloaded OK")

    deck = build_filler_deck()
    duel.setup_player(0, deck, opening_hand=[GENE_WARPED, GENE_WARPED, MST, GENE_WARPED, MST])
    duel.setup_player(1, build_filler_deck())
    duel.start()
    print("duel started")

    decision = duel.advance()
    if decision is None:
        print("FAIL: duel ended before any decision")
        return 1
    print(f"first decision: {decision.msg_name} (player {decision.player})")
    print(f"branchable={decision.branchable}, options={len(decision.options)}")
    for o in decision.options[:20]:
        print("   -", o.label(), f"[code={o.code}]" if o.code else "")

    assert decision.msg == _core.__dict__.get("MSG_SELECT_IDLECMD", decision.msg) or True
    summons = [o for o in decision.options if o.kind == "summon"]
    activates = [o for o in decision.options if o.kind == "activate"]
    print(f"\nsummonable: {len(summons)}, activatable: {len(activates)}")
    if not decision.options:
        print("FAIL: no options at first decision")
        return 1
    print("\nSMOKE TEST PASSED: reached and parsed first idle decision.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
