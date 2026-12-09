"""颜料检测／矿床两类证据，禁止把候选矿点自动当作供应事实。"""
import json
from .geography import ROOT

def read_catalog(root=ROOT):
    data=json.loads((root/"research/mineral_catalog.json").read_text(encoding="utf-8"))
    refs=data["references"]
    ids=set()
    result=[]
    for row in data["materials"]:
        id_,name,color,role,occurrence,provenance,sources,locs=row
        if id_ in ids or not sources or any(s not in refs for s in sources):
            raise ValueError(f"材料条目缺少唯一编号或有效文献：{id_}")
        ids.add(id_)
        result.append(dict(id=id_,name=name,color=color,role=role,occurrence=occurrence,
                           provenance=provenance,sources=sources,locations=locs))
    for loc in data["locations"].values():
        p=loc["coord"]
        if loc["source"] not in refs or (p is not None and not (-180<=p[0]<=180 and -90<=p[1]<=90)):
            raise ValueError("矿床条目的文献或经纬度不合法。")
        if loc.get("map_feature") and p is None:
            raise ValueError("没有已核坐标的矿床不能上图。")
    if any(k not in data["locations"] for r in result for k in r["locations"]):
        raise ValueError("目录关联了未知矿床。")
    return {**data,"materials":result}
