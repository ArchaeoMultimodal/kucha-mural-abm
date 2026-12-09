"""离线研究底图：从原有 GeoJSON 读取，不描摹参考截图。"""
from dataclasses import dataclass
import json
from math import cos, radians
from .geography import ROOT

EXTENTS={
    "regional": ((68,34.4,96.3,45.2), 5, 2, 300),
    "local": ((80.7,41.08,83.86,42.58), .5, .25, 25),
}
SOURCES={
    "regional":("Natural Earth 1:1000 万；龟兹河线补自局部水系", "https://www.naturalearthdata.com/downloads/10m-physical-vectors/"),
    "local":("中科院渭干—库车河现代水系、绿洲和流域", "https://geodoi.ac.cn/WebCn/doi.aspx?Id=3214"),
}

@dataclass(frozen=True)
class Projection:
    bounds: tuple
    width: int
    height: int

    @property
    def transform(self):
        west,south,east,north=self.bounds
        ratio=cos(radians((south+north)/2))
        scale=min(max(1,self.width-76)/((east-west)*ratio),max(1,self.height-43)/(north-south))
        return (self.width/2,self.height/2,(west+east)/2,(south+north)/2,scale*ratio,scale)

    def point(self, coord):
        x,y,cx,cy,sx,sy=self.transform
        return x+(coord[0]-cx)*sx,y-(coord[1]-cy)*sy

    def inverse(self, x, y):
        ox,oy,cx,cy,sx,sy=self.transform
        return cx+(x-ox)/sx,cy-(y-oy)/sy

    def contains(self, coord):
        west,south,east,north=self.bounds
        return west<=coord[0]<=east and south<=coord[1]<=north

def load_layers(root=ROOT):
    return {view:json.loads((root/f"data/{view}.geojson").read_text(encoding="utf-8"))["features"]
            for view in EXTENTS}

def lines(g):
    if g["type"]=="LineString":
        yield g["coordinates"]
    elif g["type"] in ("MultiLineString","Polygon"):
        yield from g["coordinates"]
    elif g["type"]=="MultiPolygon":
        for poly in g["coordinates"]:
            yield from poly

def clip_segment(a,b,bounds):
    """Liang–Barsky：按经纬范围裁剪线段。"""
    west,south,east,north=bounds
    x,y=a
    dx,dy=b[0]-x,b[1]-y
    lo,hi=0.,1.
    for p,q in ((-dx,x-west),(dx,east-x),(-dy,y-south),(dy,north-y)):
        if not p:
            if q<0:return None
        elif p<0:
            lo=max(lo,q/p)
        else:
            hi=min(hi,q/p)
        if lo>hi:return None
    return ((x+lo*dx,y+lo*dy),(x+hi*dx,y+hi*dy))

def clip_line(path,bounds):
    output=[]
    for a,b in zip(path,path[1:]):
        part=clip_segment(a,b,bounds)
        if part:
            start,end=part
            if not output or abs(output[-1][0]-start[0])+abs(output[-1][1]-start[1])>1e-9:
                if len(output)>1:yield output
                output=[start]
            output.append(end)
        elif output:
            if len(output)>1:yield output
            output=[]
    if len(output)>1:yield output

def clip_polygon(ring,bounds):
    """按矩形范围裁剪地理面外环。"""
    west,south,east,north=bounds
    points=list(ring)
    for axis,threshold,sign in ((0,west,1),(0,east,-1),(1,south,1),(1,north,-1)):
        if not points:break
        result=[]
        for a,b in zip(points[-1:]+points[:-1],points):
            ai=(a[axis]-threshold)*sign>=0
            bi=(b[axis]-threshold)*sign>=0
            if ai!=bi:
                t=(threshold-a[axis])/(b[axis]-a[axis])
                result.append((a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])))
            if bi:result.append(b)
        points=result
    return points
