import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from abm.evidence import audit, read_evidence
from abm.experiments import compare, distribution
from abm.geography import ROOT, Geography, Node, Edge, distance, load_network
from abm.reporting import report
from abm.simulation import run

class GeographyTests(unittest.TestCase):
    def test_distance_and_shorter_detour(self):
        self.assertAlmostEqual(distance((80,0),(81,0)),111.195,places=2)
        names={k:Node(k,(80,41),"example") for k in ("a","b","c")}
        geo=Geography(names,[Edge("ab","a","b",90,1,False,""), Edge("ac","a","c",15,1,True,""),
                              Edge("cb","c","b",20,1,False,"")], [1,5], 1)
        self.assertEqual(geo.cost("a","b",0,1), (35, ("ac","cb")))
        self.assertEqual(geo.cost("a","b",1,1), (90, ("ab",)))
        with self.assertRaises(ValueError):
            geo.cost("a","unreachable",0,1)

class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.geo,self.cfg=load_network()

    def test_no_supply_expires_without_negative_orders(self):
        cfg=copy.deepcopy(self.cfg)
        for spec in cfg["sources"]:
            spec["chance"]=0
        result=run(self.geo,cfg,"central",123,76,trace=True)
        self.assertGreater(sum(s["ordered"] for s in result["sites"].values()),0)
        self.assertTrue(all(s["expired"]==s["ordered"] and s["filled"]==0 for s in result["sites"].values()))
        self.assertFalse(any(e["kind"] in ("dispatch","purchase") for e in result["events"]))

    def test_equal_inputs_and_real_market_changes(self):
        a=run(self.geo,self.cfg,"central",53,72,trace=True)
        b=run(self.geo,self.cfg,"distributed",53,72,trace=True)
        self.assertEqual(a,run(self.geo,self.cfg,"central",53,72,trace=True))
        self.assertNotEqual(a,run(self.geo,self.cfg,"central",54,72,trace=True))
        def exogenous(r):
            return [tuple(e[k] for k in ("step","order","budget")) for e in r["events"] if e["kind"]=="order"], [
                tuple(e[k] for k in ("step","lot","units")) for e in r["events"] if e["kind"]=="dispatch"]
        self.assertEqual(exogenous(a),exogenous(b))
        self.assertTrue(any(e.get("market")=="aksu" and e["kind"]=="arrival" for e in b["events"]))
        self.assertFalse(any(e.get("market")=="aksu" for e in a["events"]))

    def test_tiny_example_links_arrival_and_purchase(self):
        names={k:Node(k,(80,41),"example") for k in ("origin","market","cave")}
        geo=Geography(names,[Edge("delivery","origin","market",1,1,False,""),
                             Edge("access","market","cave",1,1,False,"")], [1],1)
        cfg={"rules":{**self.cfg["rules"],"delay_chance_by_season":[0]},
             "scenarios":{"trial":{"markets":[["market",1]]}},"sources":[{"id":"west","entry":"origin",
             "chance":1,"quantity":[4,4],"price":1}],"teams":[{"id":"t","site":"cave",
             "active":[0,1],"budget":[99,99],"patience":4,"chance":1}]}
        result=run(geo,cfg,"trial",17,7,trace=True)
        buys=[e for e in result["events"] if e["kind"]=="purchase"]
        arrivals={e["lot"]:e for e in result["events"] if e["kind"]=="arrival"}
        self.assertGreaterEqual(len(buys),1)
        for buy in buys:
            self.assertGreater(buy["step"],0)
            self.assertLessEqual(arrivals[buy["lot"]]["step"],buy["step"])
            self.assertEqual(buy["market"],arrivals[buy["lot"]]["market"])
        supply=result["ledger"]["west"]
        self.assertEqual(supply["dispatched"],28)
        self.assertEqual(supply["used"],len(buys))

    def test_an_empirically_undefined_share_is_not_zero(self):
        self.assertEqual(distribution([None,None])["mean"],None)
        result=compare(self.geo,self.cfg,seed=1,steps=1,runs=3,frictions=[1],
                       scenario_ids=["central","distributed"])
        self.assertIsNone(result["paired_distributed_minus_central"][0]["satisfied"]["mean"])

class EvidenceTests(unittest.TestCase):
    def test_preserves_blanks_and_deduplicates_caves(self):
        rows=read_evidence(ROOT/"research/evidence.tsv")
        a=audit(rows)
        self.assertEqual(a["positive_caves"],8)
        self.assertEqual(a["by_status"].get("not_detected",0),0)
        self.assertFalse(a["historical_fit"])
        self.assertFalse(any(r["cave"] for r in rows if r["site"]=="kumtura"))
        self.assertTrue(next(r for r in rows if r["cave"]=="77")["status"]=="unknown")

    def test_report_discloses_limit_and_escapes_source_metadata(self):
        geo,cfg=load_network()
        rows=read_evidence(ROOT/"research/evidence.tsv")
        rows[0]["locator"]="<script>untrusted</script>"
        params=dict(seed=38,steps=30,runs=2,frictions=[1],scenario_ids=["central","distributed"])
        result=compare(geo,cfg,**params)
        result["evidence_audit"]=audit(rows)
        with TemporaryDirectory(dir=ROOT) as tmp:
            report(Path(tmp),geo,cfg,rows,result,params)
            html=(Path(tmp)/"report.html").read_text()
        self.assertIn("不拟合、不排名、不推断矿源",html)
        self.assertIn("&lt;script&gt;untrusted",html)
        self.assertNotIn("<script>untrusted",html)

if __name__=="__main__":
    unittest.main()
