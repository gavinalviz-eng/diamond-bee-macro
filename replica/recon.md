# Recon map: Revolution Macro + Doze (Windows desktop)

Scope: the overnight loop (gather, convert, timed errands, reports), merged into one app
For: the user's own use
Date: 2026-12-28

## Sources

| # | source | URL | notes |
| --- | --- | --- | --- |
| 1 | Revolution site | https://revolutionmacro.com/ | feature list, FAQ |
| 2 | Revolution docs | https://revolutionmacro.com/docs/ | fields, gather settings, hotbar, planters, dispensers, bugs, webhook, rejoin |
| 3 | Revolution plans | https://revolutionmacro.com/pro | free and paid features |
| 4 | Revolution terms | https://dashboard.revolutionmacro.com/legal/tos | closed source; no reverse engineering, copying or derived competing service |
| 5 | Doze site and how it works | https://getdoze.net/how-it-works/ | reads game memory from outside the game |
| 6 | Doze docs | https://getdoze.net/docs/ | red and blue macros, planters, reports (partly read) |
| 7 | Doze licence and terms | https://getdoze.net/terms/ and the installed licence file | no decompiling, no derivative works |

Neither program was run, unpacked or decompiled. Their settings folders were
listed by file name only; no settings were opened.

## Core loop

Hive -> field -> gather until a limit -> hive -> convert -> timed errands -> repeat.

## Flows

```
F01 Gather a field     travel -> sprinkler -> pattern or token chase -> limit hit -> return -> convert
                       edge: bag never fills, focus lost, walked off course, disconnect
F02 Timed errand       due -> travel -> press E -> back to hive
F03 Planter            due -> travel -> harvest -> pick up -> replant -> back
F04 Bug run            due -> travel -> fight -> pick up -> back
F05 Buff timers        item due in the current phase -> press its hotbar key
F06 Recover            window gone or bag stalled -> rejoin -> claim hive -> resume
F07 Report             every 15/30/60 min, and when a run ends -> Discord
```

## Differences that needed a decision

| topic | Revolution | Doze | Diamond Bee |
| --- | --- | --- | --- |
| how it sees the game | screen pixels | Roblox memory | screen pixels only |
| travel | built-in map paths | built-in | built-in paths from Natro Macro, or your own |
| tokens | trained AI model | memory positions | colours the user samples |
| hive colours | blue, red, mixed | blue, red | blue, red, mixed |
| hotkeys | configurable | F1 F2 F3 | F1 F2 F3 |

## Out of scope

- Reading Roblox memory: riskier for the account.
- Revolution's trained models, both apps' artwork, code, paths, presets and file formats: theirs.
- Relay, accounts, paid tiers: their services.
- Natro's GPL-3 paths, patterns and reference pictures are used, with credit in `diamondbee/natro/CREDITS.md`.

## Size

XL for both apps in full. This version is an M: the core loop.
Hard parts: seeing tokens reliably, travel without map data, recovering when lost.
