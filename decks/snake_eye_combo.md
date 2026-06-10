# Snake-Eye Combo Reference (for ygo-combo-solver)

Deck file: `decks/snake_eye.ydk` (40 main / 15 extra). Every passcode below was
verified to exist in `vendor/BabelCDB/cards.cdb`.

## Deck Composition

### Main (40)
| x | Passcode | Name |
|---|----------|------|
| 3 | 9674034  | Snake-Eye Ash |
| 3 | 27260347 | Snake-Eyes Diabellstar |
| 2 | 72270339 | Diabellstar the Black Witch |
| 1 | 45663742 | Snake-Eye Oak |
| 1 | 12058741 | Snake-Eye Birch |
| 1 | 90241276 | Snake-Eyes Poplar |
| 3 | 89023486 | Original Sinful Spoils - Snake-Eye |
| 3 | 80845034 | WANTED: Seeker of Sinful Spoils |
| 2 | 53639887 | Divine Temple of the Snake-Eye |
| 1 | 24081957 | Sinful Spoils of Subversion - Snake-Eye |
| 3 | 85106525 | Bonfire |
| 3 | 90681088 | Legendary Fire King Ponix |
| 1 | 64182380 | Garunix Eternity, Hyang of the Fire Kings |
| 3 | 14558127 | Ash Blossom & Joyous Spring |
| 2 | 97268402 | Effect Veiler |
| 2 | 10045474 | Infinite Impermanence |
| 1 | 23434538 | Maxx "C" |
| 1 | 65681983 | Crossout Designator |
| 3 | 24224830 | Called by the Grave |

### Extra (15)
| x | Passcode | Name |
|---|----------|------|
| 2 | 48452496 | Snake-Eyes Flamberge Dragon |
| 1 | 58071334 | Snake-Eyes Doomed Dragon |
| 2 | 65741786 | I:P Masquerena |
| 2 | 29301450 | S:P Little Knight |
| 1 | 4280258  | Apollousa, Bow of the Goddess |
| 1 | 86066372 | Accesscode Talker |
| 1 | 60303245 | Salamangreat Almiraj |
| 1 | 41999284 | Linkuriboh |
| 1 | 98127546 | Underworld Goddess of the Closed World |
| 1 | 2772337  | Promethean Princess, Bestower of Flames |
| 2 | 50277355 | Cross-Sheep |

---

## (a) Test Opening Hand (give this to the solver)

Snake-Eye Ash is a famous **1-card full combo** starter. A clean, realistic
5-card opener to feed the solver:

| Passcode | Name | Role |
|----------|------|------|
| 9674034  | Snake-Eye Ash | combo starter (1-card) |
| 27260347 | Snake-Eyes Diabellstar | extender |
| 85106525 | Bonfire | searches another Snake-Eye Ash (Pyro Lv1) |
| 14558127 | Ash Blossom & Joyous Spring | hand trap (protection) |
| 10045474 | Infinite Impermanence | hand trap (protection) |

Minimal starter (for testing the 1-card line in isolation):
`9674034` (Snake-Eye Ash) alone.

---

## (b) Standard Combo Line (Snake-Eye Ash 1-card, human steps)

This is the well-established basic Snake-Eye Ash line. Names map to the
passcodes above.

1. **Normal/Special Snake-Eye Ash** (9674034). Activate its effect: tribute
   itself, then place a Level 1 FIRE Snake-Eye monster from hand/deck face-up
   in the Spell/Trap zone as a Continuous Spell. Place **Snake-Eye Oak**
   (45663742) face-up in the S/T zone.
2. **Oak's effect (as a Spell):** Special Summon 1 Level 1 FIRE from hand/deck.
   Summon back **Snake-Eye Ash** (9674034) from deck in defense.
3. **Ash's monster effect:** target the Oak in the S/T zone and Special Summon
   it. You now have Ash + Oak on the field.
4. **Link off into I:P Masquerena** (65741786) using the two monsters
   (or hold for end-board). Use Snake-Eye plays to also resolve
   **Original Sinful Spoils - Snake-Eye** (89023486): equip/redirect a Snake-Eye
   from field/GY, recurring Ash to keep adding bodies.
5. **Build toward Flamberge:** Special Summon **Snake-Eyes Flamberge Dragon**
   (48452496) by its own Special Summon condition (banishing a face-up
   Snake-Eye Continuous Spell or 2 FIRE). Flamberge revives a Snake-Eye on
   summon and can pop/recur, fueling further plays.
6. **Diabellstar package:** **Snake-Eyes Diabellstar** (27260347) sets/searches
   **WANTED: Seeker of Sinful Spoils** (80845034) which Special Summons a
   Diabellstar/Snake-Eye, adding another body and the **Diabellstar the Black
   Witch** (72270339) layer.
7. **End-board links:** make **I:P Masquerena** (65741786) end of opponent turn
   into **S:P Little Knight** (29301450) for interaction, and/or
   **Apollousa, Bow of the Goddess** (4280258) for a multi-negate.

> Exact modern lines vary by hand and by banlist; the above is the canonical
> Snake-Eye Ash basic engine flow used for solver validation, not a
> tournament-tuned maximal line.

## (c) Expected End Board

A reasonable, achievable end board off the 1-2 card opener:

- **I:P Masquerena** (65741786) in hand-trap-protected backrow form, ready to
  make **S:P Little Knight** (29301450) on the opponent's turn (banish 1
  monster, target removal).
- **Snake-Eyes Flamberge Dragon** (48452496) on board (recursion + destruction).
- **Apollousa, Bow of the Goddess** (4280258) as a multi-monster-effect negate
  (negation count scales with materials used).
- A live **Original Sinful Spoils - Snake-Eye** (89023486) / **Divine Temple of
  the Snake-Eye** (53639887) loop in the S/T zone for follow-up.
- Hand-trap backup held (Ash Blossom 14558127 / Infinite Impermanence 10045474).

Net: typically **1-2 negates/interruptions** (Apollousa + S:P Little Knight)
plus Snake-Eye recursion and held hand traps. With a fuller 2-card hand the line
extends into additional disruption.
