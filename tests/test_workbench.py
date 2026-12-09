from collections import Counter
import unittest

from abm.desktop.replay_state import reconstruct, position
from abm.service import Settings, execute

class WorkbenchModelTests(unittest.TestCase):
    def test_adjustable_inputs_change_supply_and_demand(self):
        args=dict(seed=21,runs=2,steps=72,frictions=(1,))
        standard=execute(Settings(**args))
        starved=execute(Settings(**args,supply_scale=0,aksu_share=.7))
        idle=execute(Settings(**args,demand_scale=0))
        self.assertEqual(standard.result["runs"][0]["demand"],starved.result["runs"][0]["demand"])
        self.assertGreater(standard.result["runs"][0]["ledger"]["west"]["dispatched"],0)
        self.assertEqual(starved.result["runs"][0]["ledger"]["west"]["dispatched"],0)
        self.assertEqual(starved.config["scenarios"]["distributed"]["markets"][0],["aksu",.7])
        self.assertEqual(idle.result["runs"][0]["demand"],0)
        self.assertIsNone(idle.result["runs"][0]["satisfied"])

    def test_frames_match_ledgers_and_site_output(self):
        experiment=execute(Settings(runs=2,steps=72,frictions=(1,),supply_scale=.55))
        result=experiment.result
        sites=tuple(dict.fromkeys(t["site"] for t in experiment.config["teams"]))
        for s in experiment.params["scenario_ids"]:
            trace=[e for e in result["representative_trace"] if e["scenario"]==s]
            markets=[m for m,_ in experiment.config["scenarios"][s]["markets"]]
            frames=reconstruct(72,trace,markets,sites)
            ledger=next(r["ledger"] for r in result["runs"] if r["scenario"]==s)
            self.assertEqual(sum(frames[-1].inventory.values()),sum(x["stock"] for x in ledger.values()))
            self.assertEqual(sum(e["units"] for e in frames[-1].voyages),sum(x["in_transit"] for x in ledger.values()))
            for site in sites:
                row=next(r for r in result["sites"] if r["scenario"]==s and r["site"]==site)
                self.assertEqual(frames[-1].workshops[site],dict(ordered=row["ordered"],filled=row["filled"],
                                                               pending=row["open"],expired=row["expired"]))

    def test_route_interpolation(self):
        points={"first":(0,0),"middle":(0,10),"last":(30,10)}
        edges={"a":("first","middle"),"b":("last","middle")}
        ship=dict(step=0,estimated_arrival=4,path=["a","b"])
        self.assertEqual(position(ship,2,edges,points,"first"),(10,10))
        self.assertEqual(position(ship,4,edges,points,"first"),(30,10))

    def test_invalid_inputs(self):
        for field in (dict(frictions=(0,)),dict(aksu_share=1),dict(demand_scale=float("nan")),dict(steps=0)):
            with self.subTest(field=field),self.assertRaises(ValueError):
                Settings(**field)
