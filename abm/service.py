"""实验执行与档案导出，供命令行和桌面工作台共同调用。"""
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import tempfile
from time import perf_counter

from .evidence import audit, read_evidence
from .experiments import compare
from .geography import ROOT, Geography, load_network
from .reporting import report, write_json, write_tsv

@dataclass(frozen=True)
class Settings:
    seed: int = 20261208
    steps: int = 72
    runs: int = 32
    frictions: tuple[float, ...] = (0.8, 1.0, 1.5)
    scenario: str = "all"
    supply_scale: float = 1.0
    demand_scale: float = 1.0
    aksu_share: float | None = None

    def __post_init__(self):
        if not 1 <= self.runs <= 1000 or not 1 <= self.steps <= 2000:
            raise ValueError("重复数须为 1–1000，时步须为 1–2000。")
        if not 1 <= len(self.frictions) <= 10 or any(not .1<=f<=5 for f in self.frictions):
            raise ValueError("运输摩擦须为 0.1–5，最多 10 组。")
        if not 0<=self.supply_scale<=1 or not 0<=self.demand_scale<=1.5:
            raise ValueError("供货系数须为 0–1，需求系数须为 0–1.5。")
        if self.aksu_share is not None and not 0<self.aksu_share<1:
            raise ValueError("阿克苏分货比例须严格介于 0 和 1 之间。")
        if self.scenario not in {"all","central","distributed"}:
            raise ValueError("未知分销情景。")

@dataclass
class Experiment:
    geography: Geography
    config: dict
    evidence: list[dict]
    result: dict
    params: dict

def execute(settings, root=ROOT):
    geo,cfg=load_network(root)
    for source in cfg["sources"]:
        source["chance"] *= settings.supply_scale
    for team in cfg["teams"]:
        team["chance"] = min(1, team["chance"]*settings.demand_scale)
    if settings.aksu_share is not None:
        share=settings.aksu_share
        cfg["scenarios"]["distributed"]["markets"]=[["aksu",share],["kuqa",1-share]]
    rows=read_evidence(root/"research/evidence.tsv")
    ids=tuple(cfg["scenarios"]) if settings.scenario=="all" else (settings.scenario,)
    params=dict(seed=settings.seed,steps=settings.steps,runs=settings.runs,
                frictions=list(dict.fromkeys(settings.frictions)),scenario_ids=ids)
    start=perf_counter()
    result=compare(geo,cfg,**params)
    result["simulation_seconds"]=round(perf_counter()-start,4)
    params.update(supply_scale=settings.supply_scale,demand_scale=settings.demand_scale,
                  aksu_share=settings.aksu_share)
    result.update(evidence_audit=audit(rows),parameters=params,network_assumptions=cfg,
                  node_coordinates={k:{"name":n.name,"coordinates":n.coordinates,"source":n.source}
                                    for k,n in geo.nodes.items()},evidence_records=rows)
    return Experiment(geo,cfg,rows,result,params)

def save(experiment, root=ROOT) -> Path:
    parent=root/"results"
    if parent.resolve()!=parent:
        raise ValueError("results 不是项目内的普通目录，停止写入。")
    parent.mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix=datetime.now().strftime("abm-%Y%m%d-%H%M%S-"),dir=parent))
    result=experiment.result.copy()
    write_tsv(out/"site_runs.tsv",result.pop("sites"))
    events=result.pop("representative_trace")
    with (out/"event_trace.jsonl").open("w",encoding="utf-8") as stream:
        for event in events:
            print(json.dumps(event,ensure_ascii=False,allow_nan=False),file=stream)
    write_json(out/"experiment.json",result)
    report(out,experiment.geography,experiment.config,experiment.evidence,result,experiment.params,events)
    return out/"report.html"
