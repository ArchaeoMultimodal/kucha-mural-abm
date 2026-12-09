"""由结果事件还原步末状态；完全独立于 Tk 控件。"""
from collections import Counter
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Frame:
    inventory: dict
    workshops: dict
    voyages: tuple
    events: tuple

def reconstruct(steps, events, markets, sites):
    buckets=[[] for _ in range(steps)]
    for e in events:
        if not 0<=e["step"]<steps:
            raise ValueError("事件时步越界。")
        buckets[e["step"]].append(e)
    frames=[]
    inventory=Counter(dict.fromkeys(markets,0))
    workshops={id_:Counter(dict.fromkeys(("ordered","pending","filled","expired"),0)) for id_ in sites}
    ships={}
    for current in buckets:
        for e in current:
            kind=e["kind"]
            if kind=="dispatch":
                ships[e["lot"]]=e
            elif kind=="arrival":
                ships.pop(e["lot"])
                inventory[e["market"]]+=e["units"]
            elif kind=="order":
                workshops[e["site"]].update(("ordered","pending"))
            elif kind in ("purchase","expired"):
                w=workshops[e["site"]]
                w["pending"]-=1
                if kind=="purchase":
                    inventory[e["market"]]-=e["units"]
                    w["filled"]+=1
                else:
                    w["expired"]+=1
        frames.append(Frame(dict(inventory),{k:dict(v) for k,v in workshops.items()},tuple(ships.values()),tuple(current)))
    return frames

def position(ship, step, edges, points, source):
    current=source
    route=[points[current]]
    for edge_id in ship["path"]:
        a,b=edges[edge_id]
        if current not in (a,b):
            raise ValueError("不连续的运输路径。")
        current=b if current==a else a
        route.append(points[current])
    segments=[(p,q,math.dist(p,q)) for p,q in zip(route,route[1:])]
    progress=(step-ship["step"])/max(1,ship["estimated_arrival"]-ship["step"])
    remaining=sum(length for _,_,length in segments)*max(0,min(1,progress))
    for (x,y),(u,v),length in segments:
        if length and remaining<=length:
            ratio=remaining/length
            return x+(u-x)*ratio,y+(v-y)*ratio
        remaining-=length
    return route[-1]
