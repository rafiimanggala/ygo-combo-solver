# ygo-combo-solver

A Yu-Gi-Oh **combo solver** — a "chess engine for Yu-Gi-Oh." Give it a deck and an
opening hand; it searches for the best line of play and the strongest end board it
can reach, then prints the steps.

It does this by driving the real Yu-Gi-Oh rules engine (EDOPro's `ygopro-core`) from
Python, so card effects are resolved exactly — no effect logic is reimplemented.

```
$ python -m ygosolver solve decks/snake_eye.ydk \
      --hand "Snake-Eye Ash,Snake-Eyes Diabellstar,Bonfire,Ash Blossom & Joyous Spring,Infinite Impermanence"

=== BEST LINE ===
   1. Normal Summon: Ash Blossom & Joyous Spring
   2. Activate: Bonfire
   3. Choose: Snake-Eyes Poplar
   4. Choose: Divine Temple of the Snake-Eye
   5. Activate: Divine Temple of the Snake-Eye
   6. Choose: Snake-Eyes Diabellstar
   7. Special Summon: I:P Masquerena
   8. Choose: Snake-Eyes Poplar
   9. Chain: Snake-Eyes Diabellstar
  10. Special Summon: Snake-Eyes Doomed Dragon

=== END BOARD ===
  monsters: Snake-Eyes Diabellstar, Snake-Eyes Doomed Dragon, I:P Masquerena
  backrow : Divine Temple of the Snake-Eye
```

## The core idea

Yu-Gi-Oh has ~13,000 cards, each with unique text. That makes it look impossible to
model. Two insights make it tractable:

1. **Don't model the effects — reuse the engine.** `ygopro-core` (the open-source core
   behind EDOPro) already implements every card as a Lua script with exact rulings,
   chains, timing and SEGOC. We compile it to a shared library and call it as a
   deterministic simulator. The "rules problem" is already solved.

2. **Points can't *find* a combo — only *rank* a board.** A combo is a *sequence*
   problem (card A must resolve before card B helps), not an additive value problem.
   Summing per-card scores erases exactly the dependencies that make a combo work.
   So:
   - **finding the line = search** over the simulator;
   - **scoring the result = a points/evaluation function**, exactly like a chess engine's
     board evaluation. Points rank positions the search has already reached; they never
     pick a move.

## Architecture

```
 Layer 6  Evaluation (eval.py) ......... score the END board   <- "points" live HERE
 Layer 5  Search (search.py) ........... replay-based DFS finds the line
 Layer 4  Simulation (duel.py) ......... drive the duel, parse decisions, read board
 Layer 3  Rules engine (ygopro-core) ... chains, timing, SEGOC  (reused, not written)
 Layer 2  Card scripts (CardScripts) ... ~13k Lua effect scripts (reused)
 Layer 1  Card metadata (cards.cdb) .... type/atk/level/... bitmasks
```

Python modules:

| File | Role |
|------|------|
| `ygosolver/_core.py` | ctypes binding to the `OCG_*` C API |
| `ygosolver/carddb.py` | reads `cards.cdb`, fills `OCG_CardData` for the engine |
| `ygosolver/duel.py` | duel lifecycle, message-loop, decision parsing, auto-responses |
| `ygosolver/messages.py` | little-endian wire reader/writer |
| `ygosolver/board.py` | parses board state via `OCG_DuelQueryLocation` |
| `ygosolver/search.py` | replay search with transposition table + budgets |
| `ygosolver/eval.py` | end-board evaluation (the heuristic points) |
| `ygosolver/cli.py` | `solve` / `search` commands |

## How the search works

`ygopro-core` has no state-clone API, so the search is **replay-based**: each node
replays its action prefix from a fresh duel. The engine is made deterministic with
`DUEL_PSEUDO_SHUFFLE`, so replays are reproducible. A transposition set on the board
signature prunes states reached by different orderings, and node/time/depth budgets
bound the search. Every frontier board is scored; the best one wins.

The search branches at the decisions that matter for combos — which effect to
activate (idle), which trigger to chain, which single target/summon to pick — and
auto-resolves the mechanical sub-decisions (placement, position, costs) with a default
policy.

## Setup

macOS / arm64 (also works on Linux with minor tweaks). Requires Xcode CLT + Homebrew.

```bash
bash tools/setup.sh        # clones ygopro-core + CardScripts + BabelCDB, builds libocgcore.dylib
python tests/test_smoke.py # sanity check against the real engine
```

`tools/setup.sh` builds Lua 5.4 **as C++** (required so Lua errors propagate as C++
exceptions instead of `longjmp`-ing over the engine's destructors) and links it into
`libocgcore.dylib`.

## Usage

```bash
# find a combo
python -m ygosolver solve decks/snake_eye.ydk --hand "Snake-Eye Ash,Snake-Eyes Diabellstar,Bonfire,..." \
       --nodes 2000 --time 60 --verbose

# look up passcodes
python -m ygosolver search "Snake-Eye"
```

Decks are standard `.ydk` files. The opening hand accepts passcodes or card names.

## Status & roadmap

This is the foundation of a three-phase plan; **Phase 0 + 1 are working**:

- **Phase 0 — Foundation** ✅ engine built, bound, controllable from Python.
- **Phase 1 — Combo solver** ✅ replay search + eval; finds real Snake-Eye lines.
- **Phase 2 — Disruption** ⏳ branch lines under hand traps ("if Ashed at X, then …").
- **Phase 3 — Full auto-player** ⏳ ISMCTS / RL over full games with hidden info.

Honest limitations today:

- The default sub-decision policy is simple, so very deep lines may be missed; making
  more sub-decisions branchable improves quality at the cost of search size.
- The eval function is a first-pass heuristic (board presence + a small curated table
  of strong end-board pieces). Tuning it — and especially encoding *which* negates
  matter — is the highest-leverage improvement.
- Search is DFS with a node budget; it is not guaranteed optimal.

## License & credits

The vendored engine `ygopro-core` and `CardScripts` are by **edo9300 / ProjectIgnis**
and are licensed **AGPL-3.0** (the core) — this project links them and is for
research/personal use. Card data from **ProjectIgnis/BabelCDB**. Huge thanks to the
EDOPro project for the open-source engine that makes this possible.
