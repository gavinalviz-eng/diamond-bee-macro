# Architecture: Diamond Bee Macro

Python 3.8+ standard library (ctypes), with a local web page as the window. The server
listens on 127.0.0.1 only. The YOLO detector alone needs onnxruntime and numpy.

| file | job |
| --- | --- |
| `diamondbee/win.py` | Windows only: find the Roblox window, send keys, copy screen pixels |
| `diamondbee/core.py` | settings schema, checking, saving, presets |
| `diamondbee/patterns.py` | gathering shapes as closed loops of (right, forward) steps in studs |
| `diamondbee/vision.py` | backpack fill and token finding |
| `diamondbee/routes.py` | record and store walked routes |
| `diamondbee/engine.py` | the loop; talks to the game only through an `io` object so tests can simulate it |
| `diamondbee/report.py` | Discord webhook |
| `diamondbee/paths.py` | loads every path and plays it by distance at the current speed |
| `diamondbee/movement.py` | reaction delay, smoothing and tapped keys for detected targets |
| `diamondbee/detect/` | detectors, the detection process, and its link to the engine |
| `diamondbee/app.py` | everything the page and hotkeys can do |
| `diamondbee/server.py`, `window.py` | serve the page, open it, end when it closes |
| `web/` | the page: `css/tokens.css`, `js/components`, `js/pages` |

## Rules the engine keeps

1. All waiting goes through `Engine.wait`. It handles stop, pause and lost focus
   in one place: keys are released, the timeline freezes, then keys go back down.
2. Input is sent only while Roblox is the foreground window.
3. Every trip starts from the respawn point, so errors cannot add up.
4. Walks inside a field are tracked, and undone before the walk home.
5. A run uses a snapshot of the settings; edits apply at the next start. Detection
   settings and the walk speed are the exceptions: they apply at once.
6. Problems are found before a run starts, not halfway through the night.

## Data (in `data/`, next to the app)

`config.json` settings, `routes.json` recorded walks, `state.json` last time each
errand ran, `patterns/*.json` custom shapes, `models/*.onnx` detection models,
`training/` saved pictures, `browser/` the window's own browser profile. Exported presets leave out the
webhook URL and private server link.
