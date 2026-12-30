"""Reading the Quest and Inventory tabs: real pictures, real Windows text reader, fake game."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from diamondbee import core, log, reader, win  # noqa: E402
from diamondbee.engine import SCAN, Engine  # noqa: E402
from diamondbee.reader import Line, NoReader  # noqa: E402
from test_diamondbee import FakeGame, ROUTES, config  # noqa: E402

W, VIEW = 340, 360          # the list on screen, in pixels
QUESTS = [
    ("Sunflower Start", [("Collect 100 Pollen from the Sunflower Field.", "45%")]),
    ("Treat Tutorial", [("Feed 1 Treat to a bee.", "Complete!")]),
    ("Fun In The Sunflowers", [("Collect 250,000 Pollen from the Sunflower Field.", "12%")]),
    ("Zebra Moon Parade", [("Collect 7,500 Red Pollen.", "1,500/7,500"), ("Defeat 5 Ladybugs.", "2/5")]),
    ("Bamboo Boogie", [("Collect 90,000 Pollen from the Bamboo Field.", "88%")]),
    ("Mission For Mushrooms", [("Collect 250,000 Pollen from the Mushroom Field.", "0%")]),
    ("Leisurely Lowlands", [("Collect 100,000 Pollen from the Clover Field.", "71%")])]
OWNED = [("Royal Jelly", 1204), ("Ticket", 87), ("Gumdrops", 312), ("Micro-Converter", 46),
         ("Tacky Planter", 1), ("Wobbly Zephyr", 9), ("Field Dice", 140), ("Glitter", 23),
         ("Moon Charm", 268), ("Star Jelly", 6), ("Stinger", 77), ("Petal Planter", 1)]
ABOUT = "Opens a menu when you select it."

DRAW = r"""
Add-Type -AssemblyName System.Drawing
$job = [Console]::In.ReadToEnd() | ConvertFrom-Json
$small = New-Object Drawing.Bitmap $job.w, $job.h
$g = [Drawing.Graphics]::FromImage($small)
$g.TextRenderingHint = 'AntiAliasGridFit'
$g.Clear([Drawing.Color]::FromArgb(255, 226, 196, 120))
foreach ($r in $job.boxes) {
  $brush = New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(255, $r[4], $r[5], $r[6]))
  $g.FillRectangle($brush, $r[0], $r[1], $r[2], $r[3]) }
foreach ($t in $job.texts) {
  $font = New-Object Drawing.Font 'Segoe UI', $t[3], 'Bold', 'Pixel'
  $g.DrawString($t[0], $font, [Drawing.Brushes]::Black, $t[1] + 1, $t[2] + 1)
  $g.DrawString($t[0], $font, [Drawing.Brushes]::White, $t[1], $t[2]) }
$big = New-Object Drawing.Bitmap ($job.w * 2), ($job.h * 2), 'Format32bppRgb'
$g2 = [Drawing.Graphics]::FromImage($big)
$g2.InterpolationMode = 'HighQualityBilinear'
$g2.DrawImage($small, 0, 0, $job.w * 2, $job.h * 2)
$all = New-Object Drawing.Rectangle 0, 0, $big.Width, $big.Height
$bits = $big.LockBits($all, 'ReadOnly', 'Format32bppRgb')
$bytes = New-Object byte[] ($bits.Stride * $big.Height)
[Runtime.InteropServices.Marshal]::Copy($bits.Scan0, $bytes, 0, $bytes.Length)
[IO.File]::WriteAllBytes($job.path, $bytes)
"""


def draw(folder, name, texts, boxes, tall):
    """A whole list as one tall picture, at double size like GameIO.region gives."""
    path = os.path.join(folder, name)
    job = {"w": W, "h": tall, "texts": texts, "boxes": boxes, "path": path}
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", DRAW], check=True, timeout=60,
                   input=json.dumps(job).encode())
    with open(path, "rb") as fh:
        return win.Frame(W * 2, tall * 2, fh.read())


def pictures(folder):
    y, texts, boxes = 6, [], []
    for name, rows in QUESTS:
        boxes.append([4, y, W - 8, 24, 60, 90, 150])
        texts.append([name, 10, y + 2, 17])
        y += 28
        for text, shown in rows:
            boxes.append([4, y, W - 8, 38, 60, 130, 70])
            texts += [[text, 10, y + 2, 13], [shown, 10, y + 19, 13]]
            y += 42
        y += 14
    quest = draw(folder, "q", texts, boxes, y)
    y, texts, boxes = 6, [], []
    for name, count in OWNED:
        boxes += [[4, y, 48, 48, 120, 80, 40], [56, y, W - 60, 48, 90, 110, 140]]
        texts += [[name, 62, y + 2, 16], [ABOUT, 62, y + 26, 12], ["x{:,}".format(count), 8, y + 28, 13]]
        y += 56
    return quest, draw(folder, "i", texts, boxes, y)


class Tabs(FakeGame):
    """Clicking a tab button toggles its list. The wheel scrolls it, or zooms the camera."""

    def __init__(self, lists, notch=55, opened=None, deaf=0):
        super().__init__()
        self.lists, self.notch, self.opened, self.deaf = lists, notch, opened, deaf
        self.offset, self.zoomed = {0: 200, 1: 300}, 0

    def mouse(self, down):
        at = self.mouse_at
        super().mouse(down)
        if down and at and at[0] * 1280 < 120 and round(at[1] * 720) == 120:
            tab = 0 if at[0] * 1280 > 60 else 1
            self.opened = None if self.opened == tab else tab

    def shown(self):
        return {None: [], 0: [("questlog", 64, 100)], 1: [("itemmenu", 10, 100)]}[self.opened]

    def wheel(self, notches):
        if self.opened is None:
            self.zoomed += 1
            return
        if self.deaf:
            self.deaf -= 1
            return
        most = max(0, self.lists[self.opened].h - VIEW * 2)
        self.offset[self.opened] = min(most, max(0, self.offset[self.opened]
                                                 - notches * self.notch * 2))

    def region(self, *_):
        if self.opened is None:
            return win.Frame(W * 2, VIEW * 2, bytes((60, 140, 60, 0)) * (W * VIEW * 4))
        whole, row = self.lists[self.opened], W * 8
        start = self.offset[self.opened] * row
        return win.Frame(W * 2, VIEW * 2, whole.data[start:start + VIEW * 2 * row])


def scan(game, eyes, **kw):
    logs, saved = [], []
    cfg = config(**kw)
    e = Engine(game, cfg, ROUTES, log=logs.append, reader=eyes, save_scan=saved.append)
    e.run(SCAN)
    return e, saved, logs


class WholeScan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eyes = reader.Reader()
        cls.folder = tempfile.TemporaryDirectory()
        cls.lists = pictures(cls.folder.name)

    @classmethod
    def tearDownClass(cls):
        cls.eyes.close()
        cls.folder.cleanup()

    def check(self, game):
        e, saved, logs = scan(game, self.eyes)
        self.assertEqual(len(saved), 1, logs)
        got = saved[0]
        self.assertEqual(got["notes"], [])
        self.assertEqual([q["name"] for q in got["quests"]], [
            n if log.find_quest(n) == [] else log.find_quest(n)[0]["name"] for n, _ in QUESTS])
        shown = [[o["done"] for o in q["objectives"]] for q in got["quests"]]
        self.assertEqual(shown, [[45], [100], [12], [20, 40], [88], [0], [71]])
        self.assertFalse(got["quests"][3]["known"])
        self.assertEqual({i["name"]: i["count"] for i in got["items"]}, dict(OWNED))
        self.assertTrue(all("menu" in i["about"] for i in got["items"]), got["items"])
        self.assertEqual((game.zoomed, game.opened), (0, None))
        self.assertEqual(log.clean(json.loads(json.dumps(got))), got)

    def test_reads_everything_from_a_list_left_half_way(self):
        self.check(Tabs(self.lists))

    def test_tab_was_already_open_and_big_scroll_steps(self):
        self.check(Tabs(self.lists, notch=150, opened=0))

    def test_a_missed_scroll_does_not_end_it_early(self):
        game = Tabs(self.lists)
        game.offset = {0: 0, 1: 0}
        game.deaf = 6                   # five going up, then the first one down
        self.check(game)

    def test_wrong_points_never_scroll_the_game(self):
        game = Tabs(self.lists)
        game.mouse = lambda down: None
        _, saved, _ = scan(game, self.eyes)
        self.assertEqual(game.zoomed, 0)
        self.assertEqual(len(saved[0]["notes"]), 2)


class Parsing(unittest.TestCase):
    def test_progress(self):
        for text, want in (("45%", 45), ("Pollen. 1,500/7,500", 20), ("1.5M / 3M", 50),
                           ("Complete!", 100), ("Complete 3 quests", None), ("Collect 5 Treats", None),
                           ("9/4", 100), ("250%", None)):
            self.assertEqual(log.progress(text), want, text)

    def test_misread_letters(self):
        self.assertEqual(log.find_quest("Sunfl0wer Start")[0]["name"], "Sunflower Start")
        self.assertEqual(log.find_item("Micro-Convertcr"), "Micro-Converter")
        self.assertEqual(log.find_item("Blueberries"), "Blueberry")
        self.assertEqual(log.find_item("Red Drive"), "Red Drive")
        self.assertEqual(log.find_quest("Collect pollen"), [])
        self.assertEqual(log._split("x1O2 Glitter"), ("Glitter", 102))
        self.assertEqual(log._split("Glitter x5"), ("Glitter", 5))

    def test_a_jump_past_the_view_is_reported(self):
        s = log.Scroll(100)
        s.add([Line("Alpha one", 0, 10, 50, 10)])
        s.add([Line("Omega two", 0, 10, 50, 10)])
        self.assertEqual(s.gaps, 1)
        self.assertEqual([t for t, *_ in s.lines()], ["Alpha one", "Omega two"])

    def test_unreadable_lines_are_kept(self):
        found, stray = log.quests([("?? smudge 12", 0, 0, 10), ("Treat Tutorial", 0, 20, 10)])
        self.assertEqual((len(found), found[0]["missing"] > 0, stray), (1, True, ["?? smudge 12"]))
        found, _ = log.items([("Glue", 60, 0, 10), ("Sticky.", 60, 15, 10)])
        self.assertIsNone(found[0]["count"])
        for junk in (None, [], {"quests": 4}, {"quests": [{}], "items": []}):
            self.assertEqual(log.clean(junk)["quests"], [])


class InARun(unittest.TestCase):
    def test_a_broken_reader_does_not_end_the_run(self):
        class Broken:
            def read_all(self, frame):
                raise NoReader("no reader")
        game, logs = Tabs([None, None]), []
        game.region = lambda *_: win.Frame(1, 1, bytes(4))
        cfg = config(scan_every=30)
        self.assertEqual(core.problems(cfg, ROUTES), [])
        e = Engine(game, cfg, ROUTES, log=logs.append, reader=Broken())
        e._mark = game.now()
        self.assertTrue(e._cycle())
        self.assertFalse(e._scan_due())
        self.assertTrue(any("not read" in t for t in logs))


if __name__ == "__main__":
    unittest.main()
