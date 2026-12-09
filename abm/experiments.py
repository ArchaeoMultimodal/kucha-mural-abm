"""以匹配随机种子的多次试验比较情景，输出分布而非排名。"""
from collections import Counter
from statistics import mean
from .simulation import run

def rate(numerator, denominator):
    return numerator/denominator if denominator else None

def distribution(values):
    v = sorted(x for x in values if x is not None)
    def quantile(p):
        ix = p*(len(v)-1)
        lo = int(ix)
        hi = min(len(v)-1, lo+1)
        return v[lo]+(v[hi]-v[lo])*(ix-lo)
    return ({"mean":mean(v),"p10":quantile(.1),"p90":quantile(.9),"n":len(v)}
            if v else {"mean":None,"p10":None,"p90":None,"n":0})

def metrics(result):
    totals = Counter()
    for counts in result["sites"].values():
        totals.update(counts)
    return {"demand":totals["ordered"],
            "satisfied":rate(totals["filled"],totals["ordered"]),
            "waiting":rate(totals["wait_steps"],totals["filled"]),
            "west_channel":rate(totals["channel:west"],totals["filled"])}

def compare(geo,cfg,*,seed,steps,runs,frictions,scenario_ids):
    repeats, traces, summaries, pairs, sites = [], [], [], [], []
    for friction in frictions:
        by_scenario = {}
        for id_ in scenario_ids:
            rows = []
            for i in range(runs):
                result = run(geo,cfg,id_,seed+i,steps,friction,trace=i==0)
                key = {"scenario":id_,"seed":seed+i,"friction":friction}
                vals = metrics(result)
                rows.append(vals)
                repeats.append({**key,**vals,"edge_units":result["edge_units"],"ledger":result["ledger"]})
                for name,s in result["sites"].items():
                    sites.append({**key,"site":name,"ordered":s.get("ordered",0),"filled":s.get("filled",0),
                                  "expired":s.get("expired",0),"open":s.get("open",0),
                                  "west_units":s.get("channel:west",0),
                                  "unknown_units":s.get("channel:unknown",0)})
                if i==0:
                    traces.extend({**key, **event} for event in result["events"])
            by_scenario[id_] = rows
            summaries.append({"scenario":id_,"label":cfg["scenarios"][id_]["label"],
                              "friction":friction,
                              **{k:distribution(x[k] for x in rows) for k in rows[0]}})
        if set(by_scenario) == {"central","distributed"}:
            cmp = {}
            for k in ("satisfied","waiting","west_channel"):
                cmp[k] = distribution(b[k]-a[k] if a[k] is not None and b[k] is not None else None
                                      for a,b in zip(by_scenario["central"],by_scenario["distributed"]))
            pairs.append({"friction":friction, **cmp})
    return {"summaries":summaries,"paired_distributed_minus_central":pairs,
            "runs":repeats,"representative_trace":traces,"sites":sites}
