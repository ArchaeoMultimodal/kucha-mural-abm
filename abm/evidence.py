"""审计检测覆盖。不得将文献空白转写成未检出或矿源归属。"""
import csv
from collections import Counter
from pathlib import Path

ALLOWED = {"detected", "not_detected", "unknown"}

def read_evidence(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    seen = set()
    for row in rows:
        id_ = row["id"]
        if id_ in seen or row["status"] not in ALLOWED or not row["source"].startswith("https://"):
            raise ValueError(f"证据表不合法：{id_}")
        seen.add(id_)
        if row["granularity"] not in {"sample", "cave", "group"}:
            raise ValueError(f"记录尺度不合法：{id_}")
        if row["status"] == "not_detected" and (not row["method"] or not row["sampling"]):
            raise ValueError(f"未检出必须有检测方法与采样说明：{id_}")
    return rows

def audit(rows):
    positives = {(r["site"], r["cave"]) for r in rows
                 if r["status"] == "detected" and r["cave"]}
    return {
        "records": len(rows),
        "by_status": dict(Counter(r["status"] for r in rows)),
        "by_granularity": dict(Counter(r["granularity"] for r in rows)),
        "positive_caves": len(positives),
        "positive_cave_keys": sorted([list(x) for x in positives]),
        "historical_fit": False,
        "origin_inference": False,
        "reason": "本版只审计非系统采样的公开记录。未建立可比的同时期跨窟群抽样框和矿源判别数据，不拟合、不排名、不推断矿源。"
    }
