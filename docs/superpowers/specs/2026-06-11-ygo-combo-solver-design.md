# Yu-Gi-Oh Combo Solver — Design

Date: 2026-06-11
Status: Phase 0 + Phase 1 implemented and verified.

## Goal

A "chess engine for Yu-Gi-Oh": given a deck and an opening hand, find the best line of
play and the strongest reachable end board, including (later) the best play through
disruption. The challenge the user raised — "card effects are too complex to model" —
is resolved by **not modelling effects** and reusing an existing rules engine.

## Key decisions

1. **Reuse `ygopro-core` (EDOPro) as a deterministic simulator.** ~13k card effects are
   already encoded as Lua scripts with exact rulings. We compile the core to a shared
   library and call it via its `OCG_*` C API from Python (ctypes). No effect logic is
   reimplemented.
2. **Separate "find the line" from "score the board."** Finding a combo is a search /
   pathfinding problem; an additive per-effect point system cannot find combos because
   it erases card-to-card dependencies. Points belong only in the end-board evaluation
   (like a chess eval), to rank boards the search has already reached.
3. **Replay-based search.** The engine has no clone API, so each search node replays its
   action prefix from a fresh duel; `DUEL_PSEUDO_SHUFFLE` makes this deterministic. A
   transposition table on the board signature prunes; node/time/depth budgets bound it.

## Architecture (6 layers)

1. Card metadata — `cards.cdb` (bitmask fields).
2. Card scripts — `CardScripts/*.lua` (effect mechanics).
3. Rules engine — `ygopro-core` (chains, timing, SEGOC) → `libocgcore.dylib`.
4. Simulation — `duel.py` drives the message loop, parses decisions, reads board state.
5. Search — `search.py` replay DFS + transposition + budgets.
6. Evaluation — `eval.py` scores the end board (the heuristic "points").

## Roadmap

- **Phase 0 — Foundation** ✅ build engine, bind C API, card/script readers, duel loop.
- **Phase 1 — Combo solver** ✅ replay search + eval; finds real Snake-Eye lines.
- **Phase 2 — Disruption** ⏳ model opponent hand-trap interrupts (ISMCTS / contingency
  trees: "if Ashed at step X, alternative line Y").
- **Phase 3 — Auto-player** ⏳ full-game agent with hidden information.

## Notable engineering findings (as-built)

- Lua must be compiled **as C++** so script errors raise C++ exceptions rather than
  `longjmp` over the engine's C++ destructors (UB). Homebrew's C-compiled Lua is
  incompatible; we build the bundled Lua submodule as C++.
- The vendored `meson.build` listed a non-existent `group.cpp`; we build via a manual
  compile script (`tools/build-ocgcore.sh`) instead.
- Wire protocol (reverse-engineered from source): `OCG_DuelGetMessage` returns
  length-prefixed frames (`u32 len` + body; `body[0]` = message type). `loc_info` is 10
  bytes (`u8 controler, u8 location, u32 sequence, u32 position`). Responses are read by
  the engine element-indexed (`returns.at<T>(pos)` → byte `pos*sizeof(T)`).
- `OCG_DuelProcess` returns AWAITING only for `Select*` processors; the prompt requiring
  a response is always the last message in the batch.

## Validation

`tests/test_smoke.py` (engine reachable, first decision parsed) and
`tests/test_search.py` (Snake-Eye opening combos into an extra-deck board, score > 200)
both pass against the real engine.
