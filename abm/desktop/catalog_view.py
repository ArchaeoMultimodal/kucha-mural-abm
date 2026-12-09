"""在同一窗口查询颜料检测、候选矿床及文献。"""
import tkinter as tk
from tkinter import ttk
import webbrowser
from ..catalog import read_catalog
from .views import grid_table

class CatalogView(ttk.Frame):
    def __init__(self,parent,on_locate):
        super().__init__(parent,padding=10)
        self.data=read_catalog()
        self.on_locate=on_locate
        self.selected_source={}
        self.map_targets=[]
        ttk.Label(self,text="龟兹壁画 · 颜料与矿源目录",font=("TkDefaultFont",16,"bold")).pack(anchor="w")
        ttk.Label(self,text="公开检测与矿床资料分开列；目录不补写未测窟号或未知矿床。当前模拟仍只运行青金石。",
                  wraplength=680,foreground="#486352").pack(anchor="w",pady=(2,6))
        bar=ttk.Frame(self);bar.pack(fill="x",pady=(0,5))
        ttk.Label(bar,text="检索").pack(side="left")
        self.query=tk.StringVar()
        ttk.Entry(bar,textvariable=self.query,width=26).pack(side="left",padx=5)
        self.count=ttk.Label(bar);self.count.pack(side="left")
        listing=ttk.Frame(self);listing.pack(fill="both",expand=True)
        self.tree=grid_table(listing,["材料","色系","材料／用途","原料来源状态"],[163,57,152,155],8)
        self.tree.pack(side="left",fill="both",expand=True)
        scroll=ttk.Scrollbar(listing,orient="vertical",command=self.tree.yview);scroll.pack(side="right",fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<<TreeviewSelect>>",lambda _:self.detail())
        self.info=tk.Text(self,height=8,wrap="word",relief="solid",borderwidth=1,font=("TkDefaultFont",12),
                          padx=8,pady=6,state="disabled",takefocus=True)
        self.info.pack(fill="x",pady=(8,5))
        foot=ttk.Frame(self);foot.pack(fill="x")
        self.source=ttk.Combobox(foot,state="readonly",width=35)
        self.source.pack(side="left",fill="x",expand=True)
        self.open_button=ttk.Button(foot,text="打开选中文献",command=self.open_source);self.open_button.pack(side="left",padx=4)
        self.map_button=ttk.Button(foot,text="在底图定位",command=self.locate);self.map_button.pack(side="left")
        self.rows={r["id"]:r for r in self.data["materials"]}
        self.query.trace_add("write",lambda *_:self.render())
        self.render()

    def render(self):
        picked=self.tree.selection()
        for item in self.tree.get_children():self.tree.delete(item)
        query=self.query.get().casefold().strip()
        ids=[]
        for r in self.rows.values():
            texts=[r[k] for k in ("name","color","role","occurrence","provenance")]
            texts += [self.data["locations"][k]["name"] for k in r["locations"]]
            if query and query not in " ".join(texts).casefold():continue
            state=("候选矿床／未归源" if r["locations"] else "不等同采购颜料" if "变色" in r["role"] or "土样" in r["role"]
                   else "无矿床" if "非矿物" in r["role"] or "有机" in r["role"] else "未归源")
            self.tree.insert("","end",iid=r["id"],values=(r["name"],r["color"],r["role"],state))
            ids.append(r["id"])
        if ids:self.tree.selection_set(picked[0] if picked and picked[0] in ids else ids[0])
        self.count.configure(text=f"{len(ids)} / {len(self.rows)} 条")
        self.detail()

    def detail(self):
        items=self.tree.selection()
        lines=[]
        self.selected_source={}
        self.map_targets=[]
        if items:
            r=self.rows[items[0]]
            lines=[f'【检测证据】{r["occurrence"]}',f'【来源判断】{r["provenance"]}']
            refs=list(r["sources"])
            for id_ in r["locations"]:
                loc=self.data["locations"][id_]
                xy=loc["coord"]
                geo=f"　{xy[0]:.5f}°E，{xy[1]:.5f}°N" if xy else ""
                lines.append(f'【矿床对照】{loc["name"]}{geo}：{loc["type"]}。')
                refs.append(loc["source"])
                if loc.get("map_feature"):self.map_targets.append(loc["map_feature"])
            self.selected_source={self.data["references"][key][0]:self.data["references"][key][1] for key in refs}
        self.info.configure(state="normal")
        self.info.delete("1.0","end")
        self.info.insert("1.0","\n".join(lines) if lines else "没有匹配条目。")
        self.info.configure(state="disabled")
        self.source.configure(values=list(self.selected_source))
        if self.selected_source:self.source.current(0)
        else:self.source.set("")
        self.open_button.configure(state="normal" if self.selected_source else "disabled")
        self.map_button.configure(state="normal" if self.map_targets else "disabled")

    def open_source(self):
        if self.source.get() in self.selected_source:
            webbrowser.open(self.selected_source[self.source.get()])

    def locate(self):
        if self.map_targets:self.on_locate(self.map_targets[0])
