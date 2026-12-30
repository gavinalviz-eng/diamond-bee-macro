"""The progression plan: prices, order, and what the tab is told."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diamondbee import atlas, core, progress  # noqa: E402
from diamondbee.app import Controller, Refused  # noqa: E402
from test_extras import Told  # noqa: E402


def plan(bees, done=(), **kw):
    cfg = core.defaults()
    cfg["settings"]["bees"] = bees
    cfg["progress_done"] = list(done)
    cfg["progress"].update(kw)
    return progress.view(cfg)


class Plan(unittest.TestCase):
    def test_the_list_is_sound(self):
        self.assertEqual(len(progress.IDS), len(progress.STEPS))
        self.assertEqual([s.stage for s in progress.STEPS], sorted(s.stage for s in progress.STEPS))
        self.assertEqual(sum(progress.SLOTS), 3421214977088)      # the total the wiki gives
        for s in progress.STEPS:
            for item in s.items:
                self.assertIn(item, progress.FROM)
        for field in progress.FIELD_OF.values():
            self.assertIn(field, atlas.NAMES)
        covered = [n for s in progress.STEPS if s.kind == "slots" for n in range(s.bees + 1, int(s.id[4:]) + 1)]
        self.assertEqual(covered, list(range(26, 51)))
        for colour in progress.COLOURS:
            for _, bees, _ in progress.FINAL[colour]:
                self.assertLessEqual(sum(bees.values()), 50)

    def test_there_is_a_next_step_from_zero_to_the_end(self):
        for colour in progress.COLOURS:
            bees, done, seen = 1, [], []
            for _ in range(200):
                v = plan(bees, done, colour=colour)
                if not v["next"]:
                    break
                seen.append(v["next"])
                step = next(s for s in progress.STEPS if s.id == v["next"])
                self.assertLessEqual(step.bees, bees)
                if step.kind == "slots" or step.id.startswith("bees"):
                    bees = int(step.id[4:])
                else:
                    done.append(step.id)
            self.assertEqual(bees, 50)
            wanted = {s.id for s in progress.STEPS if not s.optional and s.colour in ("", colour)}
            self.assertEqual(set(seen), wanted)

    def test_cheaper_slots_come_before_the_dipper(self):
        order = [s.id for s in progress.STEPS]
        self.assertLess(order.index("slot33"), order.index("dipper"))
        self.assertLess(progress.SLOTS[33 - 26], 150e6)
        self.assertGreater(progress.SLOTS[34 - 26], 150e6)
        self.assertLess(order.index("ssa"), order.index("colour"))

    def test_slots_you_have_cost_nothing(self):
        step = next(s for s in progress.STEPS if s.id == "slot33")
        self.assertEqual(progress.cost(step, 32), progress.SLOTS[7])
        self.assertEqual(progress.cost(step, 25), sum(progress.SLOTS[:8]))

    def test_materials_down_to_the_fruit(self):
        self.assertEqual(progress.raw({"Blue Extract": 2}), {"Royal Jelly": 20, "Blueberry": 100})
        self.assertEqual(progress.raw({"Glitter": 1}), {"Royal Jelly": 25, "Pineapple": 125 + 375, "Strawberry": 375,
                                                        "Blueberry": 375, "Magic Bean": 1})

    def test_bee_by_bee_covers_the_hive(self):
        self.assertEqual([n for a, b, *_ in progress.BEE_BY_BEE for n in range(a, b + 1)], list(range(1, 51)))
        self.assertEqual([b["first"] for b in plan(25)["by_bee"] if b["now"]], [26])
        for _, _, goals in progress.QUESTS:
            self.assertEqual([g[0] for g in goals], sorted(g[0] for g in goals))

    def chores(self, step, **have):
        cfg = core.defaults()
        cfg["settings"]["bees"] = 35
        cfg["progress"]["ahead"] = 1
        order = [s.id for s in progress.STEPS]
        cfg["progress_done"] = order[:order.index(step)]
        have = {k.replace("_", " "): v for k, v in have.items()}
        return progress.chores(cfg, lambda n: have.get(n, 0))

    def test_chores_make_what_they_can_and_pick_the_rest(self):
        # The Bubble Mask: 500 Blueberry, 50 Blue Extract, 25 Oil, 15 Glitter
        makes, picks = self.chores("mask2", Blueberry=700, Royal_Jelly=90, Oil=25, Glitter=15)
        self.assertEqual(makes, [("Blue Extract", 4)])          # 500 of the 700 are for the mask itself
        self.assertEqual(picks, {"Blueberry": 2300, "Royal Jelly": 410})
        self.assertEqual(self.chores("mask2", Blueberry=500, Blue_Extract=50, Oil=25, Glitter=15), ([], {}))

    def test_ticking_steps_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            app = Controller(d, io=Told(), hotkeys=False)
            try:
                app.set_step("dipper", True, True)
                done = app.store.cfg["progress_done"]
                self.assertIn("rake", done)
                self.assertNotIn("parachute", done)
                self.assertNotIn("port2", done)
                app.set_step("dipper", False)
                self.assertNotIn("dipper", app.store.cfg["progress_done"])
                with self.assertRaises(Refused):
                    app.set_step("moon", True)
                self.assertEqual(core.clean(app.store.cfg)["progress_done"], app.store.cfg["progress_done"])
                self.assertEqual(core.clean(dict(app.store.cfg, progress_done=["x", "rake"]))["progress_done"], ["rake"])
            finally:
                app.close()


if __name__ == "__main__":
    unittest.main()
