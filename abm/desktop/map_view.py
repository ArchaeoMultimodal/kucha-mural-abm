"""工作台的双尺度地理底图与独立 ABM 事件叠层。"""
from collections import defaultdict
from math import ceil, cos, radians
import tkinter as tk
from ..cartography import EXTENTS, Projection, clip_line, clip_polygon, clip_segment, lines, load_layers
from .replay_state import position

WEST="#176e91"
UNKNOWN="#a45023"
SALE="#146f4f"
INK="#233630"
PAPER="#f8f6ee"
STYLE={
  "mountain":("#d9e0d2","#859789"),"sand":("#ead5ad","#ad824e"),"basin":(None,"#9b9280"),
  "lake":("#c8e1e7","#527f99"),"water":(None,"#307498"),"tributary":(None,"#7aa6b6"),
  "oasis":(None,"#548557"),"catchment":(None,"#8f8d79"),
}
ORDER=("mountain","sand","basin","catchment","oasis","tributary","water","lake")
PRIORITY=("site","mine","mountain","sand","water","approx","city","oasis","lake","basin","catchment")

class GeographicCanvas(tk.Canvas):
    def __init__(self,parent,on_select):
        super().__init__(parent,height=270,background=PAPER,highlightthickness=1,highlightbackground="#acb6a5")
        self.layers=load_layers()
        self.view="regional"
        self.model=None
        self.on_select=on_select
        self.features=[]
        self.projection=None
        self.show_overlays=True
        self.visible_batches=0
        self.bind("<Configure>",lambda _:self.redraw())
        self.bind("<Button-1>",self.identify)

    def set_view(self,view):
        self.view=view
        self.redraw()

    def toggle_overlay(self,visible):
        self.show_overlays=bool(visible)
        self.draw_overlay()

    def update_frame(self,trial,case,frame,step):
        self.model=trial,case,frame,step
        self.draw_overlay()

    def coords(self,coordinates):
        return [v for coord in coordinates for v in self.projection.point(coord)]

    def identify(self,event):
        if self.projection is None:return
        pos=self.projection.inverse(event.x,event.y)
        if not self.projection.contains(pos):return
        near=[((x-event.x)**2+(y-event.y)**2,f) for x,y,f in self.features
              if (x-event.x)**2+(y-event.y)**2<=120]
        f=min(near,key=lambda q:q[0])[1] if near else None
        self.on_select(f,pos)

    def redraw(self):
        self.delete("all")
        self.features=[]
        width,height=self.winfo_width(),self.winfo_height()
        if width<30 or height<30:return
        bounds,dx,dy,km=EXTENTS[self.view]
        self.projection=Projection(bounds,width,height)
        project=self.projection.point
        west,south,east,north=bounds
        tl=project((west,north))
        br=project((east,south))
        self.create_rectangle(*tl,*br,fill="#fbf8ee",outline="#9ca798")
        layers=defaultdict(list)
        for f in self.layers[self.view]:
            layers[f["properties"]["kind"]].append(f)
        for kind in ORDER:
            fill,stroke=STYLE[kind]
            for feature in layers[kind]:
                g=feature["geometry"]
                if fill:
                    polygons=g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]]
                    for polygon in polygons:
                        if not polygon:continue
                        outer=clip_polygon(polygon[0],bounds)
                        if len(outer)>2:
                            self.create_polygon(*self.coords(outer),fill=fill,outline=stroke,width=1)
                        for ring in polygon[1:]:
                            hole=clip_polygon(ring,bounds)
                            if len(hole)>2:self.create_polygon(*self.coords(hole),fill="#fbf8ee",outline=stroke,width=1)
                else:
                    for line in lines(g):
                        for part in clip_line(line,bounds):
                            opt={"dash":(4,3)} if kind in ("basin","catchment") else {}
                            self.create_line(*self.coords(part),fill=stroke,width=1.5 if kind=="water" else 1,**opt)
        lon=ceil(west/dx)*dx
        while lon<east:
            x,y=project((lon,south))
            self.create_line(x,tl[1],x,br[1],dash=(1,5),fill="#9ba492")
            self.create_text(x,y+10,text=f"{lon:g}°E",fill=INK,font=("TkDefaultFont",9))
            lon+=dx
        lat=ceil(south/dy)*dy
        while lat<north:
            x,y=project((west,lat))
            self.create_line(tl[0],y,br[0],y,dash=(1,5),fill="#9ba492")
            self.create_text(x-4,y,text=f"{lat:g}°N",anchor="e",fill=INK,font=("TkDefaultFont",9))
            lat+=dy
        self.create_rectangle(*tl,*br,outline="#899785")
        used=[(tl[0]+4,br[1]-28,tl[0]+91,br[1]-1),(br[0]-40,tl[1],br[0],tl[1]+20)]
        for kind in PRIORITY:
            for feature in layers[kind]:
                p=feature["properties"]
                geo=feature["geometry"]
                is_point=geo["type"]=="Point"
                coord=geo["coordinates"] if is_point else p.get("label")
                if not coord or not self.projection.contains(coord):continue
                x,y=project(coord)
                label="Sar-e-Sang 矿床" if kind=="mine" else p["name"]
                color=("#9b3a30" if kind in ("site","approx") else "#78407f" if kind=="mine"
                       else "#225d82" if kind in ("water","lake") else "#394c3d")
                if is_point:
                    self.features.append((x,y,feature))
                    r=3.4
                    if kind=="mine":self.create_polygon(x,y-5,x+5,y,x,y+5,x-5,y,fill=color,outline=PAPER)
                    elif kind=="city":self.create_rectangle(x-3,y-3,x+3,y+3,fill=color,outline=PAPER)
                    else:self.create_oval(x-r,y-r,x+r,y+r,fill=PAPER if kind=="approx" else color,outline=color,width=1.5)
                offers=[(7,-9,"w"),(7,10,"w"),(-7,-10,"e"),(-7,10,"e"),(9,23,"w"),(-9,23,"e")] if is_point else [(0,0,"center"),(0,-12,"center"),(0,12,"center")]
                for ox,oy,anchor in offers:
                    item=self.create_text(x+ox,y+oy,text=label,anchor=anchor,fill=color,
                                          font=("TkDefaultFont",11,"bold" if kind in ("mountain","sand","mine") else "normal"))
                    box=self.bbox(item)
                    if box[0]<tl[0] or box[2]>br[0] or box[1]<tl[1] or box[3]>br[1] or any(
                        box[0]<b[2]+2 and box[2]+2>b[0] and box[1]<b[3]+1 and box[3]+1>b[1] for b in used):
                        self.delete(item)
                    else:
                        used.append(box);break
        y=br[1]-8
        x=tl[0]+8
        lat=self.projection.inverse(x,y)[1]
        end=x+self.projection.transform[4]*km/(111.195*cos(radians(lat)))
        self.create_line(x,y,end,y,fill=INK,width=2)
        self.create_text((x+end)/2,y-9,text=f"{km} km",fill=INK,font=("TkDefaultFont",9))
        self.create_text(br[0]-8,tl[1]+11,text="↑ 北",anchor="e",fill=INK,font=("TkDefaultFont",10))
        self.draw_overlay()

    def draw_overlay(self):
        self.delete("simulation")
        self.visible_batches=0
        if self.projection is None or not self.model or not self.show_overlays:return
        trial,_,frame,step=self.model
        nodes=trial.geography.nodes
        edges={e.id:(e.a,e.b) for e in trial.geography.edges}
        starts={s["id"]:s["entry"] for s in trial.config["sources"]}
        seen={v for e in frame.events if e["kind"]=="purchase" for v in e["path"]}
        for id_,(a,b) in edges.items():
            clipped=clip_segment(nodes[a].coordinates,nodes[b].coordinates,self.projection.bounds)
            if clipped:
                opt={"fill":SALE,"width":3} if id_ in seen else {"fill":"#665847","width":1.6,"dash":(4,4)}
                self.create_line(*self.coords(clipped),tags="simulation",**opt)
        # Point highlights are shown only for recorded events in the current step.
        for e in frame.events:
            key={"arrival":"market","purchase":"site","expired":"site"}.get(e["kind"])
            node=nodes.get(e[key]) if key else None
            if not node or not self.projection.contains(node.coordinates):
                continue
            x,y=self.projection.point(node.coordinates)
            color={"arrival":"#2b699a","purchase":SALE,"expired":"#ac462c"}[e["kind"]]
            self.create_oval(x-9,y-9,x+9,y+9,outline=color,width=2.5,tags=("simulation","event_flash"))
        # Use projected positions for interpolation, then mask everything outside this map view.
        points={k:self.projection.point(n.coordinates) for k,n in nodes.items()}
        for ship in frame.voyages:
            x,y=position(ship,step,edges,points,starts[ship["channel"]])
            if not self.projection.contains(self.projection.inverse(x,y)):continue
            self.visible_batches+=1
            if ship["channel"]=="west":
                self.create_oval(x-4.5,y-4.5,x+4.5,y+4.5,fill=WEST,outline=PAPER,tags="simulation")
            else:
                self.create_polygon(x,y-5,x+5,y,x,y+5,x-5,y,fill=UNKNOWN,outline=PAPER,tags="simulation")
