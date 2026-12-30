# Credits

`paths.json`, `patterns.json`, `images.json` and `planters.json` are made from other people's work, under the GNU General Public
License, version 3. The full text is in `LICENSE`.

- **Paths:** converted from the path files and boss walks of
  [Natro Macro](https://github.com/NatroTeam/NatroMacro) v1.1.2, by the Natro Team and its contributors.
- **Patterns:** 15 patterns from the
  [Paths-Patterns collection](https://github.com/NatroTeam/Paths-Patterns). Each author and source link is
  in `patterns.json`. The points come from the waypoint list that Doze publishes under the same licence.
- **Pictures:** the small reference pictures in `images.json`, and the positions and colours of the game's
  interface in `diamondbee/hud.py`, come from Natro Macro v1.1.2. The search itself is written new.
- **Planter growth:** how fast each planter grows in each field, in `planters.json`, comes from the table in
  Natro Macro's `natro_macro.ahk`, read December 29, 2026.
- **Field sizes:** the distances from the middle of each field to its edges, in `atlas.py`, come from the same file.
- `atlas.py` and `guide.py` follow how Natro finds the hive, the cannon and the E button.

## What was changed (December 29, 2026)

- The AutoHotkey movements were turned into plain lists of steps.
- Places to check against landmarks were added.
- Forward and back were swapped in the pattern points, to match this macro.
- The pictures were unpacked and put together in one file.
- One key that does not exist (`{FwdKey down}`) was left out of the Blueberry Dispenser cannon path.

## If you share this macro

Because it includes these files, share it under the GPL-3.0 with its source code, this file and `LICENSE`.

`crab.py` uses the 24 second rhythm of the Coconut Crab fight in Natro Macro (claws until second 19, then coconuts) and its
15 minute limit. The walking itself is our own.
