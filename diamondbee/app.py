"""What the app does, without any drawing. The web page and the hotkeys both call this."""
import copy
import os
import threading
import time

from . import atlas, autopilot, core, history, judge, paths, patterns, planters, progress, reader, remote, report, routes, tokens, training, win
from .detect.pipeline import Pipeline
from .engine import ALL, ENTER, ROLL, SCAN, Engine, due
from .hud import SMALLEST, Hud

BLANK = {"gather_s": 0, "trips": 0, "bags": 0, "tokens": 0, "errands": 0, "rejoins": 0}


class Refused(Exception):
    """The request cannot be done. The message is shown to the user."""


class Controller:
    def __init__(self, folder, io=None, hotkeys=True, exe=win.ROBLOX_EXE):
        self.filming = None
        self.lock = threading.RLock()
        self.log_lines, self.notice, self.notice_id = [], None, 0
        self.store = core.Store(folder)
        self.io = io or win.GameIO(exe)
        self.hud = Hud(self.io)
        self.engine = self.thread = self.recorder = self.awaiting = None
        self.prompt, self.testing, self.report_gap, self.next_report = "", False, 0, 0
        self.extra_routes = set()
        self.rev = 1                # goes up with every settings change, so pages can refresh
        self.pipeline = Pipeline(self.store.cfg, self.store.model_dir, self.log, exe)
        self.pipeline.apply(self.store.cfg)
        for note in self.store.notes:
            self.log(note)
        self.reader = reader.Reader()
        self._closing = threading.Event()
        self.remote = remote.Remote(lambda: self.store.cfg["reports"], self.command, self.log,
                                    link=lambda: self.store.cfg["relay"], order=self._ordered)
        self.next_honey = 0.0
        self.keys_down = {k: True for k in win.HOTKEYS}
        self._ticker = threading.Thread(target=self._tick, args=(hotkeys,), daemon=True)
        self._ticker.start()

    # ---- messages ----
    def log(self, text, once=False):
        if once and self.log_lines and self.log_lines[-1].endswith(text):
            return
        self.log_lines.append(time.strftime("%H:%M:%S  ") + text)
        del self.log_lines[:-400]

    def tell(self, title, lines):
        """Show a message box on the page, including when a hotkey caused it."""
        self.notice_id += 1
        self.notice = {"id": self.notice_id, "title": title, "lines": lines}

    # ---- settings ----
    def _saved(self, live=False):
        self.rev += 1
        try:
            self.store.save()
        except OSError as err:
            self.log("Could not save settings: %s" % err)
        self.pipeline.apply(self.store.cfg)
        if self.busy() and not live:
            self.log("Saved. Changes apply the next time you press Start.", once=True)

    def _row(self, kind, rid):
        rows = self.store.cfg.get(kind) if kind in core.LISTS else None
        for i, row in enumerate(rows or []):
            if row["id"] == rid:
                return rows, i
        raise Refused("That item no longer exists.")

    def set_value(self, group, key, value, rid=None):
        with self.lock:
            if group in core.GROUPS:
                spec, target = core.GROUPS[group], self.store.cfg[group]
            else:
                rows, i = self._row(group, rid)
                spec, target = core.LISTS[group], rows[i]
            f = next((f for f in spec if f.key == key), None)
            if not f:
                raise Refused("Unknown setting")
            value = core.check(f, value)
            if (group, key) == ("settings", "hive"):
                core.switch_hive(self.store.cfg, value)
            target[key] = value
            self._saved(live=group == "detect" or key == "move_speed")
            return target[key]

    def edit_list(self, kind, op, rid=None):
        """Add, copy, delete or move a row. Returns the id to select next."""
        with self.lock:
            if kind not in core.LISTS:
                raise Refused("Unknown list")
            rows = self.store.cfg[kind]
            word, _, thing = op.partition(" ")
            if word == "add" and (not thing or (kind == "tokens" and thing in tokens.EVERY)):
                row = core.new_row(kind, **(tokens.values(thing) if thing else {}))
                rows.insert(tokens.place(rows, thing, self.store.cfg["settings"]["hive"]) if thing else len(rows), row)
                rid = row["id"]
            else:
                rows, i = self._row(kind, rid)
                if op == "copy":
                    rows.insert(i + 1, core.new_row(
                        kind, **{k: v for k, v in rows[i].items() if k != "id"}))
                    rid = rows[i + 1]["id"]
                elif op == "delete":
                    del rows[i]
                    rid = rows[min(i, len(rows) - 1)]["id"] if rows else None
                elif op in ("up", "down"):
                    to = i + (1 if op == "down" else -1)
                    if 0 <= to < len(rows):
                        rows.insert(to, rows.pop(i))
                elif word == "to" and thing.isdigit():      # dragged to this place
                    rows.insert(min(int(thing), len(rows) - 1), rows.pop(i))
                else:
                    raise Refused("Unknown change")
            self._saved()
            return rid

    def import_preset(self, raw):
        with self.lock:
            self.store.load_preset(raw)
            self._saved()
            self.log("Preset imported.")

    # ---- routes ----
    @property
    def routes(self):
        """Yours and the built-in ones."""
        return atlas.book(self.store.routes)

    def route_names(self):
        need = core.needed(self.store.cfg)
        if self.store.cfg["quests"]["turn_in"]:
            need += [q["giver"] for q in self.store.scan["quests"] if q["giver"]]
        return list(dict.fromkeys(need + sorted(self.store.routes) + sorted(self.extra_routes)
                                  + sorted(atlas.NAMES)))

    def add_route(self, name):
        name = str(name).strip()[:80]
        if not name:
            raise Refused("Give the route a name.")
        with self.lock:
            self.extra_routes.add(name)
            self.rev += 1

    def delete_route(self, name):
        with self.lock:
            self.extra_routes.discard(name)
            if self.store.routes.pop(name, None):
                self.store.save_routes()
                self._forget(name)
            self.rev += 1

    def _forget(self, name):
        try:
            self.store.marks.forget(name)
            self.store.save_marks()
        except OSError as err:
            self.log("Could not save the check pictures: %s" % err)

    def forget_marks(self, name):
        """Learn the checkpoints of a route again."""
        with self.lock:
            if self.busy():
                raise Refused("Stop the macro first.")
            self._forget(self._real(name))
            self.rev += 1

    def _real(self, name):
        return self.routes.get(name, {}).get("map", name)

    def record(self, name):
        with self.lock:
            if self.busy():
                raise Refused("Stop the macro before recording.")
            if self.recorder:
                raise Refused("A recording is already running. Press F6 to finish it.")
            if not name:
                raise Refused("Choose a route first.")

            def begin():
                self.awaiting = None
                self.recorder = (name, routes.Recorder(self.io, win.is_down, win.KEYS,
                                                       self.store.cfg["settings"]["move_speed"]))
                self.recorder[1].start()
                self.prompt = 'Recording "%s". Press F6 when you arrive.' % name
            self._await('Ready to record "%s". Go to Roblox and press F6.' % name, begin)

    def _finish_recording(self):
        (name, rec), self.recorder = self.recorder, None
        self.awaiting = None
        route = rec.stop()
        if not route:
            self.log("No movement was recorded. Keep Roblox in front while you walk.")
        elif route["seconds"] > 900:
            self.log("That route was longer than 15 minutes, so it was not saved.")
        else:
            self.store.routes[name] = route
            self.store.save_routes()
            self._forget(name)      # it may end somewhere else now
            self.log('Saved "%s" (%.1f seconds).' % (name, route["seconds"]))
        self.rev += 1

    # ---- pointing at things in the game ----
    def _await(self, prompt, then):
        self.awaiting, self.prompt = then, prompt
        self.log(prompt)

    # ---- auto progression ----
    def set_step(self, step, done, before=False):
        """Tick a step off, or take the tick away. `before` ticks everything above it too."""
        with self.lock:
            if step not in progress.IDS or not isinstance(done, bool):
                raise Refused("Unknown step")
            have, order = set(self.store.cfg["progress_done"]), [s.id for s in progress.STEPS]
            which = order[:order.index(step) + 1] if before else [step]
            optional = {s.id for s in progress.STEPS if s.optional or s.colour}
            which = [i for i in which if i == step or i not in optional]
            have = have | set(which) if done else have - set(which) - {i for i, had in progress.PROVES.items() if step in had}
            self.store.cfg["progress_done"] = progress.clean_done(list(have))
            self._saved()

    def set_gear(self, kind, best):
        """The best thing of one kind that you own. Everything before it counts as had."""
        with self.lock:
            done = progress.set_gear(self.store.cfg["progress_done"], kind, best)
            if done is None:
                raise Refused("Unknown gear")
            self.store.cfg["progress_done"] = done
            self._saved()

    # ---- the planter planner ----
    def set_plan(self, key, value):
        with self.lock:
            plan = self.store.cfg["planner"]
            if key not in plan:
                raise Refused("Unknown setting")
            cleaned = planters.clean_plan(dict(plan, **{key: value}))
            if cleaned[key] != value:
                raise Refused("That value is not allowed.")
            self.store.cfg["planner"] = cleaned
            self._saved()

    def _idle_garden(self):
        if self.busy():
            raise Refused("Stop the macro first.")
        return self.store.garden

    def set_level(self, nectar, percent):
        """Correct a nectar level to what the game shows."""
        if nectar not in planters.NECTARS or isinstance(percent, bool) \
                or not isinstance(percent, (int, float)) or not 0 <= percent <= 100:
            raise Refused("Use 0 to 100.")
        with self.lock:
            planters.set_level(self._idle_garden(), nectar, percent, self.io.clock())
            self.store.save_garden()

    def set_cycle(self, i, planter="", field=""):
        """Tell it what is already planted, or clear a cycle."""
        with self.lock:
            cycles = self._idle_garden()["cycles"]
            if i not in range(len(cycles)):
                raise Refused("Unknown cycle")
            if planter or field:
                if planter not in planters.PLANTERS or field not in planters.NECTAR_OF:
                    raise Refused("Choose a planter and a field.")
                if any(c and n != i and (c["planter"] == planter or c["field"] == field)
                       for n, c in enumerate(cycles)):
                    raise Refused("The game allows one of each planter, and one per field.")
                cycles[i] = {"planter": planter, "field": field, "grown": 0.0,
                             "hours": planters.full_hours(planter, field)}
            else:
                cycles[i] = None
            self.store.save_garden()

    # ---- Discord commands ----
    def command(self, word, rest):
        """Do what a Discord message asked. Returns the answer to post."""
        try:
            if word == "status":
                s = self.state()
                return "%s\n%s" % (s["status"], "\n".join("%s: %s" % n for n in s["numbers"]))
            if word == "start":
                before = self.notice_id
                self.start()
                if self.notice_id != before:
                    return "Not started: " + " ".join(self.notice["lines"])
                return "Started."
            if word in ("pause", "resume"):
                if not self.busy():
                    return "The macro is not running."
                if self.engine.paused != (word == "pause"):
                    self.pause()
                return "Paused." if self.engine.paused else "Running."
            if word == "stop":
                self.stop()
                return "Stopped."
            if word == "field":
                return self._only_field(rest)
        except Refused as err:
            return str(err)
        return remote.HELP

    def _only_field(self, name):
        with self.lock:
            rows = self.store.cfg["fields"]
            hit = next((f for f in rows if f["name"].lower() == name.lower()), None)
            if not hit:
                return "Fields on your list: " + ", ".join(f["name"] for f in rows)
            for f in rows:
                f["enabled"] = f is hit
            self._saved()
            running = self.busy()
        if running:
            self.stop()
            self.thread.join(5)
            before = self.notice_id
            self.start()
            if self.notice_id != before:
                return "Stopped, but not restarted: " + " ".join(self.notice["lines"])
        return "Now gathering only in %s." % hit["name"]

    def look(self):
        """What it can see in the game right now, as [[what, answer]]. Presses nothing."""
        if not self.io.exists():
            raise Refused("Open Bee Swarm Simulator in Roblox first.")
        if not self.io.ready():
            self.io.focus()
            time.sleep(0.6)
        rows = self.hud.report()
        try:
            rows.insert(4, ("Honey", history.short(self._read_honey() or 0) or "Not read"))
        except (reader.NoReader, OSError):
            rows.insert(4, ("Honey", "Not read"))
        return [list(r) for r in rows]

    def read_bee(self):
        """Read the bee window that is open in the game: level, bond, Beequips and so on."""
        box = self.hud.roll_box()["text"] if self.io.exists() and self.hud.ready else None
        if not box:
            raise Refused("Open Bee Swarm Simulator in Roblox first.")
        if not self.io.ready():
            self.io.focus()
            time.sleep(0.6)
        frame = self.io.region(0.15, 0.1, 0.85, 0.95)
        try:
            found = judge.bee([n.text for n in self.reader.read(frame)]) if frame else {}
        except reader.NoReader as err:
            raise Refused("Text could not be read: %s" % err)
        if not found:
            raise Refused("No bee window was seen. Click a bee in your hive first, then try again.")
        return found

    def confirm(self):
        """F6: start or finish a recording."""
        with self.lock:
            if self.recorder:
                self._finish_recording()
            elif self.awaiting:
                self.awaiting()

    # ---- running ----
    def busy(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self):
        with self.lock:
            if self.busy():
                if self.engine.paused:
                    self.pause()
                return
            found = core.problems(self._for_run()[0], self._on_foot()[1], self.store.custom())
            settings, there = self.store.cfg["settings"], self.io.exists()
            if not found and not there and not settings["auto_join"]:
                found = ["Open Bee Swarm Simulator in Roblox first, or turn on Join when Roblox is closed."]
            if not found and self.hud.small():
                found = ["Make the Roblox window bigger. It needs at least %d by %d points." % SMALLEST]
            if found:
                for text in found:
                    self.log("Needed: " + text)
                self.tell("Before you start", found)
                return
            self._launch()

    def join(self):
        """Join your server and claim a hive, without starting a run."""
        with self.lock:
            if self.busy():
                raise Refused("Stop the macro first.")
            try:
                core.server_url(self.store.cfg["settings"]["private_server"])
            except ValueError as err:
                raise Refused(str(err) + ".")
            self._launch(test=ENTER)

    def test_route(self, name):
        with self.lock:
            if name not in self.routes:
                raise Refused("Choose a route first.")
            if self.busy():
                raise Refused("Stop the macro first.")
            if name not in self._on_foot()[1]:
                raise Refused("That path uses the red cannon, which is disabled in Settings, Game.")
            self._launch(test=name)

    def test_all(self):
        with self.lock:
            if self.busy():
                raise Refused("Stop the macro first.")
            self._launch(test=ALL)

    def roll(self):
        """Roll the box that is open in the game, up to the limit."""
        with self.lock:
            if self.busy():
                raise Refused("Stop the macro first.")
            found = core.roll_problems(self.store.cfg)
            if found:
                raise Refused(" ".join(found))
            self._launch(test=ROLL)

    def _ordered(self, order):
        """A message from the main account."""
        word, _, name = order.partition(" ")
        if word == "field" and name in core.GAME_FIELDS and self.busy() and self.engine.order != name:
            self.engine.order = name
            self.log("The main account is in %s." % name)

    def _read_honey(self):
        box = self.hud.honey_box()
        frame = self.io.region(*box) if box else None
        return history.read_honey([n.text for n in self.reader.read(frame)]) if frame else None

    def _honey(self):
        """Take one reading of the honey count, checked by a second look."""
        if not self.io.ready():
            return
        looks = [self._read_honey(), self._read_honey()]
        if history.agree(*looks):
            history.add(self.store.honey, self.io.clock(), looks[1])
            self.store.save_honey()

    def _try_honey(self):
        try:
            self._honey()
        except (reader.NoReader, OSError) as err:
            self.next_honey = time.monotonic() + 1800
            self.log("Your honey could not be read: %s" % err)

    def _numbers(self):
        points = history.recent(self.store.honey, 1, self.io.clock())
        return [("Honey per hour", history.short(history.per_hour(points)))] if len(points) > 1 else []

    def scan(self):
        """Read the Quest and Inventory tabs now."""
        with self.lock:
            if self.busy():
                raise Refused("Stop the macro first.")
            self._launch(test=SCAN)

    def _scanned(self, found):
        self.store.scan = found
        try:
            self.store.save_scan()
        except OSError as err:
            self.log("Could not save what was read: %s" % err)
        self.rev += 1

    def _for_run(self):
        """(settings for a run, what Auto Progression chose)"""
        cfg, routes, _ = self._on_foot()
        return autopilot.apply(cfg, routes) if cfg["progress"]["auto"] else (cfg, [])

    def _on_foot(self):
        """(settings, routes, trips left out), without the red cannon when that is switched off"""
        cfg = self.store.cfg
        return core.on_foot(cfg, self.routes) if cfg["settings"]["no_cannon"] else (cfg, self.routes, [])

    def _launch(self, test=None):
        if self.recorder:
            raise Refused("Finish the recording first. Press F6 or F3.")
        joins = test is ENTER or not test and self.store.cfg["settings"]["auto_join"]
        if not joins and not self.io.exists():
            raise Refused("Open Bee Swarm Simulator in Roblox first.")
        self.awaiting = None
        own, routes, lost = self._on_foot()
        cfg = copy.deepcopy(own if test else self._for_run()[0])
        if lost and not test:
            self.log("Skipped, because only the red cannon goes there: %s." % ", ".join(lost))
        self.engine = Engine(self.io, cfg, routes, self.store.last,
                             self.store.custom(), log=self.log, event=self._event,
                             save_last=self.store.save_last, eyes=self.pipeline,
                             speed=lambda: paths.read_speed(self.store.cfg),
                             garden=self.store.garden, save_garden=self.store.save_garden,
                             reader=self.reader, save_scan=self._scanned,
                             quests=self.store.scan, marks=self.store.marks)
        self.engine.help_folder = os.path.join(self.store.folder, "help")
        if not test and self.store.cfg["progress"]["auto"]:
            self.engine.own = copy.deepcopy(own)
        self.engine.pictures = os.path.join(self.store.folder, "crab")
        self.run_reports = cfg["reports"]
        every = self.run_reports["every"].split()[0]
        self.report_gap = int(every) * 60 if every.isdigit() else 0
        self.next_report = time.monotonic() + self.report_gap
        self.testing = bool(test)
        self.thread = threading.Thread(target=self.engine.run, args=(test,), daemon=True)
        self.thread.start()
        if self.hud.ready and not test and self.io.ready() and not self.hud.known():
            self.log("The game's top bar was not recognised, so the backpack and buffs may not be read. Set "
                     "Windows display scale to 100%, then press What it sees in Settings.")

    def pause(self):
        if self.busy():
            self.engine.toggle_pause()

    def stop(self):
        # The engine first and without waiting for the lock: stopping must never queue.
        if self.busy():
            self.engine.stop()
        with self.lock:
            if self.recorder:
                self._finish_recording()
            self.awaiting = None

    def _event(self, kind, text):
        if kind == "step":              # it bought this bee, or saw that you have it
            self.store.cfg["progress_done"] = progress.clean_done(self.store.cfg["progress_done"] + [text])
            self._saved(live=True)
            return
        if kind in ("slot", "bees"):
            self.store.cfg["settings"]["hive_slot" if kind == "slot" else "bees"] = int(text)
            self._saved(live=True)
            return
        if kind == "relay":
            self.remote.tell_alts("field " + text)
            return
        cfg = self.run_reports
        if not cfg["enabled"] or not report.valid(cfg["url"]):
            return
        frame = self.io.frame() if cfg["screenshot"] and kind != "start" else None
        if not frame and cfg["graph"] and kind in ("report", "end"):
            frame = history.picture(history.recent(self.store.honey, 12, self.io.clock()))
        report.send(cfg, kind, text, copy.deepcopy(self.engine.stats), self.engine.active,
                    frame, lambda err: err and self.log(err), self._numbers())

    def test_report(self):
        cfg, out = self.store.cfg["reports"], []
        if not report.valid(cfg["url"]):
            raise Refused("Paste a Discord webhook URL first.")
        report.send(cfg, "report", "Test from Diamond Bee Macro.", done=out.append).join(25)
        if not out or out[0]:
            raise Refused(out[0] if out else "Discord did not answer.")
        return "Sent. Check your Discord channel."

    # ---- detection extras ----
    def save_example(self):
        """One picture to train from: with its boxes when a model is running, without when not."""
        folder = os.path.join(self.store.folder, "training")
        if self.pipeline.on and self.pipeline.ready and self.pipeline.save_example(folder):
            return
        frame = self.io.frame(training.WIDE) if self.io.exists() else None
        if not frame:
            raise Refused("Open Bee Swarm Simulator in Roblox first.")
        training.save(folder, frame)
        self.log("Training picture saved.")

    def film(self):
        """Start or stop saving pictures to train from. Works with or without a run."""
        with self.lock:
            if self.filming and self.filming.on:
                self.filming.stop()
                return
            if not self.io.exists():
                raise Refused("Open Bee Swarm Simulator in Roblox first.")
            self.filming = training.Recording(self.io, os.path.join(self.store.folder, "training"), self.log)
            self.log("Recording pictures of the game window. Keep Roblox in front.")

    def open_training(self):
        folder = os.path.join(self.store.folder, "training")
        training.prepare(folder)
        os.startfile(folder)

    def retry_detection(self):
        self.pipeline.restart()

    # ---- background ----
    def _tick(self, hotkeys):
        actions = {"F1": self.start, "F2": self.pause, "F3": self.stop, "F6": self.confirm}
        while not self._closing.wait(0.03):
            for name, code in win.HOTKEYS.items() if hotkeys else ():
                down = win.is_down(code)
                fresh, self.keys_down[name] = down and not self.keys_down[name], down
                if fresh:
                    try:
                        actions[name]()
                    except Refused as err:
                        self.log(str(err))
                        self.tell("Not yet", [str(err)])
                    except Exception as err:    # one bad press must not end the hotkeys
                        self.log("%s failed: %s" % (name, err))
            if self.busy() and not self.testing and time.monotonic() >= self.next_honey:
                # On its own thread: reading may be slow, and F3 must never wait for it.
                self.next_honey = time.monotonic() + 60
                threading.Thread(target=self._try_honey, daemon=True).start()

            if (self.busy() and not self.testing and self.report_gap
                    and time.monotonic() >= self.next_report):
                self.next_report += self.report_gap
                self._event("report", self.engine.status)

    # ---- for the page ----
    def state(self):
        busy, e = self.busy(), self.engine
        if self.recorder or self.awaiting:
            kind, text = "waiting", self.prompt
        elif busy:
            kind, text = "paused" if e.paused else "running", e.status
        else:
            kind, text = "idle", e.status if e else "Ready"
        stats, active = (e.stats, e.active) if e and not self.testing else (BLANK, 0)
        trips = due(self.store.cfg, self.store.last, self.io.clock())[:5]
        return {"busy": busy, "paused": busy and e.paused, "kind": kind, "status": text,
                "numbers": report.lines(stats, active) + self._numbers(), "log": self.log_lines[-120:],
                "trips": [[t["name"], "due now" if s <= 0 else "in " + report.clock(s + 59)]
                          for s, _, t in trips],
                "notice": self.notice, "rev": self.rev,
                "garden": planters.summary(self.store.cfg["planner"], self.store.garden,
                                           self.routes, self.io.clock()),
                "seen": e.seen() if busy else None,
                "film": {"on": bool(self.filming and self.filming.on), "saved": self.filming.saved if self.filming else 0},
                "detect": self.pipeline.status(e.target if busy else "")}

    def config(self):
        with self.lock:
            return {
                "rev": self.rev, "cfg": self.store.cfg,
                "schema": {name: [f._asdict() for f in spec]
                           for name, spec in {**core.GROUPS, **core.LISTS}.items()},
                "routes": [{"name": n, "seconds": r["seconds"] if r else None,
                            "speed": r["speed"] if r else None, "built": n in atlas.NAMES,
                            "known": self.store.marks.known(self._real(n))}
                           for n in self.route_names() for r in [self.store.routes.get(n)]],
                "patterns": patterns.names(self.store.custom()), "models": self.store.models(),
                "planters": planters.catalogue(), "things": tokens.order(self.store.cfg["settings"]["hive"]), "progress": dict(progress.view(self.store.cfg, self.store.scan), doing=self._for_run()[1]), "beesmas": list(core.BEESMAS), "scan": self.store.scan,
                "tokens": list(dict.fromkeys(t["name"] for t in self.store.cfg["tokens"]))}

    def honey(self):
        """Readings of the last day, thinned out to what a graph can show."""
        points = history.recent(self.store.honey, 24, self.io.clock())
        step = max(1, len(points) // 300)
        return points[::step] + (points[-1:] if points and (len(points) - 1) % step else [])

    def close(self):
        if self.filming:
            self.filming.stop()
        self._closing.set()
        self.remote.close()
        if self.recorder:
            self.recorder[1].stop()
        if self.busy():
            self.engine.stop()
            self.thread.join(3)
        self.reader.close()
        self.pipeline.stop()
