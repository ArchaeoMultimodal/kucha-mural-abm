"""将真实事件日志包装为离线报告回放，不另运行模型。"""
from collections import defaultdict
from html import escape
import json
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"

def replay_section(geo, cfg, params, events=()):
    runs = defaultdict(list)
    for e in events:
        runs[e["scenario"],e["friction"]].append(e)
    payload = {
        "steps": params["steps"], "seed": str(params["seed"]),
        "nodes": {k:{"name":n.name,"xy":n.coordinates} for k,n in geo.nodes.items()},
        "edges": {e.id:[e.a,e.b] for e in geo.edges},
        "sources": {s["id"]:s["entry"] for s in cfg["sources"]},
        "sites": list(dict.fromkeys(t["site"] for t in cfg["teams"])),
        "runs": [
            {"scenario":key,"label":cfg["scenarios"][key]["label"],"friction":friction,
             "markets":[x[0] for x in cfg["scenarios"][key]["markets"]],
             "events":runs[key,friction]}
            for key in params["scenario_ids"] for friction in params["frictions"]
        ]
    }
    # Escaping "<" prevents input data from ending the inert JSON script element.
    data = json.dumps(payload,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    template = (ASSETS/"replay.html").read_text(encoding="utf-8")
    return (template.replace("__REPLAY_DATA__",data)
            .replace("__REPLAY_CORE__",(ASSETS/"replay_core.js").read_text(encoding="utf-8"))
            .replace("__REPLAY_UI__",(ASSETS/"replay_ui.js").read_text(encoding="utf-8"))
            .replace("__SEED__",escape(str(params["seed"]))))
