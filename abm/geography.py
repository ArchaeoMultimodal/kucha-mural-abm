"""读取空间数据、求候选网络距离与成本。没有历史道路测绘。"""
from collections import defaultdict
from dataclasses import dataclass
from heapq import heappop, heappush
import json
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

@dataclass(frozen=True)
class Node:
    name: str
    coordinates: tuple[float, float]
    source: str

@dataclass(frozen=True)
class Edge:
    id: str
    a: str
    b: str
    km: float
    multiplier: float
    mountain: bool
    note: str

def distance(a, b):
    x, y = map(radians, a)
    u, v = map(radians, b)
    h = sin((v-y)/2)**2 + cos(y)*cos(v)*sin((u-x)/2)**2
    return 12742 * asin(min(1, sqrt(h)))

class Geography:
    def __init__(self, nodes, edges, seasons, season_steps):
        self.nodes = nodes
        self.edges = edges
        self.seasons = seasons
        self.season_steps = season_steps
        self.adjacency = defaultdict(list)
        for e in edges:
            self.adjacency[e.a].append((e.b, e))
            self.adjacency[e.b].append((e.a, e))

    def cost(self, start, end, season, friction):
        """返回广义等效公里与路段 ID。通行系数不是 DEM 成果。"""
        queue = [(0.0, start, ())]
        visited = set()
        while queue:
            cost, node, path = heappop(queue)
            if node in visited:
                continue
            visited.add(node)
            if node == end:
                return cost, path
            for other, e in self.adjacency[node]:
                if other not in visited:
                    weight = e.km * e.multiplier * friction
                    if e.mountain:
                        weight *= self.seasons[season]
                    heappush(queue, (cost+weight, other, path+(e.id,)))
        raise ValueError(f"候选网络不连通：{start} → {end}")

    def season(self, step):
        return (step // self.season_steps) % len(self.seasons)

def load_network(root=ROOT):
    cfg = json.loads((root / "research/network.json").read_text(encoding="utf-8"))
    layers = {}
    for region in ("regional", "local"):
        features = json.loads((root / f"data/{region}.geojson").read_text(encoding="utf-8"))["features"]
        layers[region] = {f["properties"]["name"]: f for f in features if f["geometry"]["type"] == "Point"}
    nodes = {}
    for id_, (region, name) in cfg["nodes"].items():
        f = layers[region][name]
        lon, lat = f["geometry"]["coordinates"]
        if not (65 <= lon <= 100 and 30 <= lat <= 50):
            raise ValueError(f"经纬度不在研究区或经纬顺序错误：{name}")
        nodes[id_] = Node(name, (lon, lat), f["properties"]["source"])
    edges = []
    for id_, a, b, m, mountain, note in cfg["edges"]:
        km = distance(nodes[a].coordinates, nodes[b].coordinates)
        if km <= 0 or not .1 <= m <= 8:
            raise ValueError(f"路段距离或系数非法：{id_}")
        edges.append(Edge(id_, a, b, km, m, mountain, note))
    seasons, steps = cfg["season_multipliers"], cfg["season_steps"]
    if not seasons or any(not 0 < m <= 8 for m in seasons) or steps < 1:
        raise ValueError("季节配置不合法")
    if len({e.id for e in edges}) != len(edges):
        raise ValueError("候选路段 ID 重复")
    return Geography(nodes, edges, seasons, steps), cfg
