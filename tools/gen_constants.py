#!/usr/bin/env python3
"""Generate ygosolver/constants.py from ygopro-core's ocgapi_constants.h.

Parsing the canonical header (instead of hand-copying ~250 #defines) guarantees the
MSG_*/LOCATION_*/TYPE_*/QUERY_* values match the exact engine build we link against.
Re-run after updating the vendored core.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = ROOT / "vendor" / "ygopro-core" / "ocgapi_constants.h"
OUT = ROOT / "ygosolver" / "constants.py"

CAST = re.compile(r"\(\s*u?int\d+_t\s*\)")          # (uint64_t), (int32_t), ...
OCTAL = re.compile(r"(?<![\w.])0([0-7]+)\b")          # 0040 -> octal, but not 0x..
DEFINE = re.compile(r"^#define\s+([A-Z_][A-Z0-9_]*)\s+(.+?)\s*$")


def clean(value: str) -> str:
    value = re.split(r"/\*", value, maxsplit=1)[0]               # strip /* ... */
    value = re.split(r"//", value, maxsplit=1)[0]                 # strip // ...
    value = CAST.sub("", value)                          # drop C casts
    value = OCTAL.sub(lambda m: str(int(m.group(1), 8)), value)
    return value.strip()


def main() -> int:
    ns: dict[str, int] = {}
    order: list[str] = []
    for raw in HEADER.read_text().splitlines():
        m = DEFINE.match(raw.strip())
        if not m:
            continue
        name, val = m.group(1), clean(m.group(2))
        if not val:
            continue
        try:
            ns[name] = int(eval(val, {"__builtins__": {}}, ns))
        except Exception as exc:  # surface, don't silently skip
            print(f"WARN cannot eval {name} = {val!r}: {exc}", file=sys.stderr)
            continue
        order.append(name)

    # Reverse lookup tables that the protocol layer needs for logging/dispatch.
    msg_names = {ns[n]: n for n in order if n.startswith("MSG_")}
    phase_names = {ns[n]: n for n in order if n.startswith("PHASE_")}
    loc_names = {ns[n]: n for n in order if n.startswith("LOCATION_") and bin(ns[n]).count("1") == 1}

    lines = [
        '"""Auto-generated from vendor/ygopro-core/ocgapi_constants.h. Do not edit by hand.',
        'Regenerate with: python tools/gen_constants.py',
        '"""',
        "",
    ]
    section = None
    for n in order:
        prefix = n.split("_", 1)[0]
        if prefix != section:
            lines.append("")
            section = prefix
        lines.append(f"{n} = {ns[n]:#x}" if ns[n] >= 16 else f"{n} = {ns[n]}")

    lines += [
        "",
        "",
        f"MSG_NAMES = {msg_names!r}",
        f"PHASE_NAMES = {phase_names!r}",
        f"LOCATION_NAMES = {loc_names!r}",
        "",
    ]
    OUT.write_text("\n".join(lines))
    print(f"Wrote {OUT} with {len(order)} constants, {len(msg_names)} messages.")
    # Spot checks (fail loudly if the parser drifts).
    assert ns["MSG_SELECT_IDLECMD"] == 11, ns.get("MSG_SELECT_IDLECMD")
    assert ns["TYPE_LINK"] == 0x4000000, hex(ns["TYPE_LINK"])
    assert ns["LINK_MARKER_RIGHT"] == 0x20, hex(ns["LINK_MARKER_RIGHT"])
    assert ns["LOCATION_HAND"] == 0x02
    assert ns["RACE_YOKAI"] == 0x4000000000000000
    print("spot checks OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
