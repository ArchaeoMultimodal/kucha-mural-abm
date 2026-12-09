"""专用桌面工作台。在后台计算，在 Tk 主线程回放已完成实验。"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import tkinter as tk
from tkinter import ttk
import webbrowser

from ..service import Settings, execute, save
from .replay_state import reconstruct
from ..cartography import SOURCES
from .catalog_view import CatalogView
from .map_view import GeographicCanvas
from .views import describe_event, fill, grid_table

DEFAULT=Settings(frictions=(1,),runs=24,aksu_share=None)
MAP_VIEWS={"塔里木盆地及周边":"regional","龟兹局部（现代水系）":"local"}
PACE={"慢 · 1.6 秒／步":1600,"标准 · 0.9 秒／步":900,"快 · 0.4 秒／步":400}
SCENARIOS={"并列比较：集中与两处分销":"all","库车集中分销":"central","阿克苏与库车分销":"distributed"}

FIELDS=(
    ("friction","运输摩擦","1.0","提高路线成本与行程（0.1–5）"),
    ("supply","发车机会","1.0","两条渠道发车概率 × 该系数（0–1）"),
    ("demand","工坊需求","1.0","下单概率 × 该系数，最高为 1"),
    ("share","阿克苏分货","45","两处市场方案的分货百分比（1–99）"),
    ("steps","总时步","72","模拟时钟；不是历史月份"),
    ("runs","重复次数","24","每个情景独立重复；回放首个种子"),
    ("seed","随机种子","20261208","相同设置与种子可复现"),
)

class Workbench:
    def __init__(self, root):
        self.root=root
        root.title("龟兹青金石 · ABM 仿真工作台 0.5")
        root.geometry("1240x825")
        root.minsize(970,690)
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix="kucha-experiment")
        self.future=None
        self.closed=False
        self.trial=None
        self.frames=[]
        self.cases=[]
        self.step=0
        self.timer=None
        self.editors={}
        self.values={}
        self.status=tk.StringVar(value="正在准备默认实验")
        self.snapshot=tk.StringVar(value="尚未生成结果")
        self.frame_header=tk.StringVar()
        self.step_text=tk.StringVar(value="等待计算结果")
        self.play_status=tk.StringVar(value="等待计算结果")
        self.auto_play=tk.BooleanVar(value=True)
        self.selected=tk.StringVar()
        self.scenario=tk.StringVar(value=next(iter(SCENARIOS)))
        self.play_text=tk.StringVar(value="播放")
        self.map_choice=tk.StringVar(value=next(iter(MAP_VIEWS)))
        self.pace_choice=tk.StringVar(value=list(PACE)[1])
        self.geoinfo=tk.StringVar()
        self.geometry_source=""
        self.overlays=tk.BooleanVar(value=True)
        self._make()
        self.root.after(60,self.run)

    def _make(self):
        shell=ttk.Frame(self.root,padding=(18,13));shell.pack(fill="both",expand=True)
        top=ttk.Frame(shell)
        top.pack(fill="x",pady=(2,10))
        ttk.Label(top,text="龟兹青金石 · ABM 仿真工作台",font=("TkDefaultFont",23,"bold")).pack(anchor="w")
        ttk.Label(top,text="机制试验，不是古代路线复原或矿源鉴定。",foreground="#526759").pack(anchor="w",pady=(3,0))
        body=ttk.Frame(shell)
        body.pack(fill="both",expand=True)
        sidebar=ttk.LabelFrame(body,text="实验参数",padding=10)
        sidebar.pack(side="left",fill="y",padx=(0,12))
        ttk.Label(sidebar,text="分销情景").pack(anchor="w")
        self.scenario_box=ttk.Combobox(sidebar,textvariable=self.scenario,state="readonly",width=29,values=list(SCENARIOS))
        self.scenario_box.pack(fill="x",pady=(1,7))
        for key,title,default,hint in FIELDS:
            shelf=ttk.Frame(sidebar);shelf.pack(fill="x",pady=(3,0))
            ttk.Label(shelf,text=title).pack(side="left")
            self.values[key]=tk.StringVar(value=default)
            entry=ttk.Entry(shelf,width=11,textvariable=self.values[key],justify="right")
            entry.pack(side="right",padx=(8,0))
            self.editors[key]=entry
            ttk.Label(sidebar,text=hint,foreground="#526759").pack(anchor="w",pady=(0,2))
        presets=ttk.Frame(sidebar);presets.pack(fill="x",pady=(10,5))
        self.default_button=ttk.Button(presets,text="恢复默认",command=lambda:self.preset(False))
        self.default_button.pack(side="left",fill="x",expand=True)
        self.stress_button=ttk.Button(presets,text="缺货压力预设",command=lambda:self.preset(True))
        self.stress_button.pack(side="left",fill="x",expand=True,padx=(4,0))
        self.run_button=ttk.Button(sidebar,text="运行实验",command=self.run)
        self.run_button.pack(fill="x",pady=(3,5))
        self.export_button=ttk.Button(sidebar,text="导出本次报告",command=self.export,state="disabled")
        self.export_button.pack(fill="x")
        self.progress=ttk.Progressbar(sidebar,mode="indeterminate",length=170)
        self.progress.pack(fill="x",pady=(10,3))
        ttk.Checkbutton(sidebar,text="计算后自动播放",variable=self.auto_play).pack(anchor="w",pady=(2,2))
        ttk.Label(sidebar,textvariable=self.status,foreground="#344b40",wraplength=220).pack(anchor="w")
        pane=ttk.Frame(body);pane.pack(side="left",fill="both",expand=True)
        ttk.Label(pane,textvariable=self.snapshot,foreground="#526759",wraplength=700).pack(fill="x",pady=(0,5))
        self.tabs=ttk.Notebook(pane);self.tabs.pack(fill="both",expand=True)
        replay=ttk.Frame(self.tabs,padding=8);self.replay_tab=replay;self.tabs.add(replay,text="地理回放")
        results=ttk.Frame(self.tabs,padding=10);self.tabs.add(results,text="情景统计")
        self.catalog=CatalogView(self.tabs,self.locate_feature);self.tabs.add(self.catalog,text="颜料与矿源")
        self.tabs.bind("<<NotebookTabChanged>>",self.on_tab_change)
        controls=ttk.Frame(replay);controls.pack(fill="x")
        ttk.Label(controls,text="回放").pack(side="left",padx=(0,5))
        self.case_box=ttk.Combobox(controls,textvariable=self.selected,state="readonly",width=27)
        self.case_box.pack(side="left")
        self.case_box.bind("<<ComboboxSelected>>",lambda _:self.select_case())
        self.play_button=ttk.Button(controls,textvariable=self.play_text,width=7,command=self.toggle)
        self.play_button.pack(side="left",padx=(6,0))
        self.back_button=ttk.Button(controls,text="上一步",width=7,command=lambda:self.move(-1))
        self.back_button.pack(side="left",padx=(6,0))
        self.next_button=ttk.Button(controls,text="下一步",width=7,command=lambda:self.move(1))
        self.next_button.pack(side="left",padx=(3,0))
        timeline=ttk.Frame(replay);timeline.pack(fill="x",pady=(3,4))
        ttk.Label(timeline,textvariable=self.step_text,width=21).pack(side="left")
        self.slider=ttk.Scale(timeline,from_=0,to=1,orient="horizontal",command=self.seek)
        self.slider.pack(side="left",fill="x",expand=True)
        ttk.Label(timeline,textvariable=self.play_status,foreground="#126048",
                  font=("TkDefaultFont",12,"bold")).pack(side="left",padx=(8,2))
        self.sync=False
        map_controls=ttk.Frame(replay);map_controls.pack(fill="x",pady=(0,4))
        ttk.Label(map_controls,text="底图").pack(side="left",padx=(0,4))
        self.map_box=ttk.Combobox(map_controls,textvariable=self.map_choice,values=list(MAP_VIEWS),state="readonly",width=20)
        self.map_box.pack(side="left")
        self.map_box.bind("<<ComboboxSelected>>",lambda _:self.change_map())
        ttk.Checkbutton(map_controls,text="仿真叠层",variable=self.overlays,
                        command=self.toggle_map_overlay).pack(side="left",padx=(4,9))
        ttk.Label(map_controls,text="回放速度").pack(side="left",padx=(0,4))
        self.pace_box=ttk.Combobox(map_controls,textvariable=self.pace_choice,values=list(PACE),state="readonly",width=16)
        self.pace_box.pack(side="left")
        self.pace_box.bind("<<ComboboxSelected>>",lambda _:self.change_pace())
        self.map=GeographicCanvas(replay,self.identify_map)
        self.map.pack(fill="both",expand=True)
        geobar=ttk.Frame(replay);geobar.pack(fill="x")
        ttk.Label(geobar,textvariable=self.geoinfo,foreground="#486352",wraplength=630).pack(side="left",fill="x",expand=True)
        ttk.Button(geobar,text="查看来源",command=self.open_geo_source).pack(side="right",padx=(3,0))
        ttk.Label(replay,text="蓝线：水系　绿线：绿洲　紫菱：矿床　棕色虚线：模型候选路段　●／◆：在途批次",
                  foreground="#526759").pack(anchor="w",pady=(2,0))
        self.change_map()
        ttk.Label(replay,textvariable=self.frame_header,font=("TkDefaultFont",12,"bold"),
                  foreground="#274e3d",wraplength=650).pack(anchor="w",pady=(2,5))
        counts=ttk.Frame(replay);counts.pack(fill="x")
        counts.columnconfigure((0,1),weight=1,uniform="counts")
        self.market_table=grid_table(counts,["市场／本步到货","到货","步末库存"],[104,48,64],2)
        self.market_table.grid(row=0,column=0,sticky="ew",padx=(0,5))
        self.work_table=grid_table(counts,["石窟群","下单","待购","成交","过期"],[99,42,42,42,42],2)
        self.work_table.grid(row=0,column=1,sticky="ew")
        events=ttk.Frame(replay)
        events.pack(fill="x",pady=(6,0))
        self.events_table=grid_table(events,["本步事件","详情"],[70,510],4)
        self.events_table.pack(side="left",fill="x",expand=True)
        bar=ttk.Scrollbar(events,orient="vertical",command=self.events_table.yview)
        bar.pack(side="right",fill="y");self.events_table.configure(yscrollcommand=bar.set)
        ttk.Label(results,text="不同随机种子的结果汇总",font=("TkDefaultFont",16,"bold")).pack(anchor="w",pady=(5,6))
        ttk.Label(results,text="每个指标为均值［P10–P90］，不是考古置信区间。",wraplength=640).pack(anchor="w")
        self.summary=grid_table(results,["分销情景","履约率","平均等待（步）","西向渠道占比"],[170,144,140,144],4)
        self.summary.pack(fill="x",pady=(8,4))
        self.differences=tk.StringVar()
        ttk.Label(results,textvariable=self.differences,wraplength=640).pack(anchor="w",pady=(6,12))
        ttk.Label(results,text="各次结果、逐事件清单和参数说明可在「导出本次报告」中查看。",
                  wraplength=600,foreground="#526759").pack(anchor="w")
        for var in (*self.values.values(),self.scenario):
            var.trace_add("write",lambda *_:self.mark_dirty())

    def on_tab_change(self,_):
        if self.tabs.select()!=str(self.replay_tab):
            self.pause()

    def toggle_map_overlay(self):
        self.map.toggle_overlay(self.overlays.get())
        self.update_frame_summary()

    def change_pace(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer=self.root.after(PACE[self.pace_choice.get()],self.advance)

    def change_map(self):
        key=MAP_VIEWS[self.map_choice.get()]
        label,source=SOURCES[key]
        self.geometry_source=source
        self.geoinfo.set(f"现代底图：{label}。点击遗址或矿床读坐标。")
        self.map.set_view(key)
        self.update_frame_summary()

    def identify_map(self,feature,pos):
        if feature:
            p=feature["properties"]
            pos=feature["geometry"]["coordinates"]
            approx=p["kind"]=="approx"
            precision=2 if approx else 5
            self.geometry_source=p["source"]
            note=p.get("note") or ""
            prefix="约 " if approx else ""
            self.geoinfo.set(f'{p["name"]} · {prefix}{pos[0]:.{precision}f}°E, {pos[1]:.{precision}f}°N · {note}')
        else:
            self.geometry_source=SOURCES[MAP_VIEWS[self.map_choice.get()]][1]
            self.geoinfo.set(f"当前位置 {pos[0]:.4f}°E，{pos[1]:.4f}°N（地图拾取，不是实测点）")

    def open_geo_source(self):
        if self.geometry_source.startswith("https://"):
            webbrowser.open(self.geometry_source)

    def locate_feature(self,name):
        for visible,key in MAP_VIEWS.items():
            for f in self.map.layers[key]:
                if f["properties"]["name"]==name and f["geometry"]["type"]=="Point":
                    self.tabs.select(self.replay_tab)
                    self.map_choice.set(visible)
                    self.change_map()
                    self.identify_map(f,f["geometry"]["coordinates"])
                    x,y=self.map.projection.point(f["geometry"]["coordinates"])
                    self.map.create_oval(x-10,y-10,x+10,y+10,width=2,outline="#963589")
                    return

    def mark_dirty(self):
        if not self.future:
            self.status.set("参数有改动；点击「运行实验」更新。")

    def settings(self):
        get=lambda k:self.values[k].get()
        try:
            settings=replace(DEFAULT,seed=int(get("seed")),steps=int(get("steps")),runs=int(get("runs")),
                             frictions=(float(get("friction")),),scenario=SCENARIOS[self.scenario.get()],
                             supply_scale=float(get("supply")),demand_scale=float(get("demand")),
                             aksu_share=float(get("share"))/100)
        except ValueError as error:
            if "invalid literal" in str(error) or "could not convert" in str(error):
                raise ValueError("请填写数字；时步、重复次数和随机种子使用整数。") from error
            raise
        if settings.steps>500 or settings.runs>250:
            raise ValueError("桌面回放最多 500 步、250 次／情景；更大实验请用批量入口。")
        return settings

    def preset(self, stress):
        for key,_,default,_ in FIELDS:
            self.values[key].set({"supply":"0.55","friction":"1.5"}.get(key,default) if stress else default)
        self.scenario.set(next(iter(SCENARIOS)))

    def run(self):
        if self.future:
            return
        try:
            settings=self.settings()
        except ValueError as error:
            self.status.set(str(error))
            return
        self.pause()
        self.status.set("后台计算中…")
        self.run_button.configure(state="disabled")
        self.export_button.configure(state="disabled")
        for widget in (*self.editors.values(),self.scenario_box,self.default_button,self.stress_button):
            widget.configure(state="disabled")
        self.progress.start(12)
        self.future=self.pool.submit(execute,settings)
        self.root.after(35,self.poll)

    def poll(self):
        if self.closed or self.future is None:
            return
        if not self.future.done():
            self.root.after(35,self.poll);return
        future,self.future=self.future,None
        self.progress.stop()
        self.run_button.configure(state="normal")
        self.export_button.configure(state="normal" if self.trial else "disabled")
        for widget in (*self.editors.values(),self.default_button,self.stress_button):
            widget.configure(state="normal")
        self.scenario_box.configure(state="readonly")
        try:
            trial=future.result()
        except Exception as error:
            self.status.set(f"运行失败：{error}")
            return
        self.show_trial(trial)

    def show_trial(self, trial):
        self.trial=trial
        p=trial.params
        self.snapshot.set(f"当前结果 · 供货 {p['supply_scale']:g} ×  · 需求 {p['demand_scale']:g} ×  · 摩擦 {p['frictions'][0]:g}  · 种子 {p['seed']}  · 每情景 {p['runs']} 次")
        self.status.set(f"已算完 {len(trial.result['runs'])} 次，耗时 {trial.result['simulation_seconds']:.3f} 秒。右侧是首个种子的逐步回放。")
        self.export_button.configure(state="normal")
        self.cases=[]
        for s in trial.result["summaries"]:
            events=[e for e in trial.result["representative_trace"] if e["scenario"]==s["scenario"] and e["friction"]==s["friction"]]
            self.cases.append({"label":s["label"],"events":events,
                               "markets":[e[0] for e in trial.config["scenarios"][s["scenario"]]["markets"]]})
        self.case_box.configure(values=[c["label"] for c in self.cases])
        self.case_box.current(0);self.select_case(resume=False)
        metrics=lambda d,pct: "—" if d["mean"] is None else (
            f"{d['mean']:.1%} [{d['p10']:.1%}–{d['p90']:.1%}]" if pct else
            f"{d['mean']:.2f} [{d['p10']:.2f}–{d['p90']:.2f}]")
        fill(self.summary,[(r["label"],metrics(r["satisfied"],True),metrics(r["waiting"],False),
                            metrics(r["west_channel"],True)) for r in trial.result["summaries"]])
        pair=trial.result["paired_distributed_minus_central"]
        d=pair[0]["satisfied"] if pair else {}
        self.differences.set("同种子对照（两处 − 集中）：平均履约率差 "
                             f"{100*d['mean']:+.2f} 个百分点。"
                             if d.get("mean") is not None else "当前条件没有可用的成对履约率差。")
        if self.auto_play.get():
            self.tabs.select(self.replay_tab)
            self.start_playback()

    def select_case(self,resume=None):
        if self.case_box.current()<0:
            return
        should_resume=self.timer is not None if resume is None else resume
        self.pause()
        self.case=self.cases[self.case_box.current()]
        sites=list(dict.fromkeys(t["site"] for t in self.trial.config["teams"]))
        self.frames=reconstruct(self.trial.params["steps"],self.case["events"],self.case["markets"],sites)
        self.slider.configure(to=max(1,len(self.frames)-1))
        self.step=0
        self.show_frame()
        if should_resume:
            self.start_playback()

    def show_frame(self):
        if not self.frames:
            return
        f=self.frames[self.step]
        self.sync=True
        self.slider.set(self.step)
        self.sync=False
        self.step_text.set(f"第 {self.step} / {len(self.frames)-1} 步" + (" · 结束" if self.step==len(self.frames)-1 else ""))
        self.map.update_frame(self.trial,self.case,f,self.step)
        names=self.trial.geography.nodes
        label=lambda k:names[k].name
        fill(self.market_table,[(label(m),sum(e["units"] for e in f.events if e["kind"]=="arrival" and e["market"]==m),qty)
                                for m,qty in f.inventory.items()])
        fill(self.work_table,[(label(k),*(v[n] for n in ("ordered","pending","filled","expired"))) for k,v in f.workshops.items()])
        fill(self.events_table,[describe_event(e,label) for e in f.events] or [("—","本步没有记录事件")])
        self.update_frame_summary()
        self.update_play_status()
        if self.timer is None:
            self.play_text.set("重播" if self.step==len(self.frames)-1 else "播放")
        self.back_button.configure(state="normal" if self.step>0 else "disabled")
        self.next_button.configure(state="normal" if self.step<len(self.frames)-1 else "disabled")
        self.play_button.configure(state="normal" if len(self.frames)>1 else "disabled")

    def update_frame_summary(self):
        if not self.frames:
            return
        f=self.frames[self.step]
        labels=(("dispatch","发货"),("arrival","到货"),("order","下单"),("purchase","成交"),("expired","过期"))
        changes="  ·  ".join(f"{label} {n}" for k,label in labels
                           if (n:=sum(e["kind"]==k for e in f.events)))
        hint=""
        if not self.overlays.get():
            hint="（仿真叠层已关闭）"
        elif self.map.view=="local" and self.map.visible_batches<len(f.voyages):
            hint=f"（视野内 {self.map.visible_batches} 批，长途请切区域图）"
        self.frame_header.set(f"在途 {len(f.voyages)} 批{hint}   |   本步：{changes or '无新增事件'}")

    def update_play_status(self):
        if not self.frames:
            self.play_status.set("等待计算结果")
        elif self.timer is not None:
            self.play_status.set("▶ 正在回放")
        elif self.step==len(self.frames)-1:
            self.play_status.set("回放结束")
        else:
            self.play_status.set("已暂停")

    def seek(self,value):
        if not self.sync and self.frames:
            self.pause()
            self.step=min(len(self.frames)-1,max(0,round(float(value))))
            self.show_frame()

    def move(self,delta):
        if self.frames:
            self.pause()
            self.step=min(len(self.frames)-1,max(0,self.step+delta))
            self.show_frame()

    def toggle(self):
        if self.timer is not None:
            self.pause()
        else:
            self.start_playback()

    def start_playback(self):
        if self.timer is not None or len(self.frames)<2:
            return
        if self.step==len(self.frames)-1:
            self.step=0
            self.show_frame()
        self.play_text.set("暂停")
        self.timer=self.root.after(PACE[self.pace_choice.get()],self.advance)
        self.update_play_status()

    def advance(self):
        self.timer=None
        self.step+=1
        if self.step<len(self.frames)-1:
            self.timer=self.root.after(PACE[self.pace_choice.get()],self.advance)
        else:
            self.play_text.set("重播")
        self.show_frame()

    def pause(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer=None
        ended=self.frames and self.step==len(self.frames)-1
        self.play_text.set("重播" if ended else "播放")
        self.update_play_status()

    def export(self):
        if not self.trial:
            return
        try:
            page=save(self.trial)
            self.status.set(f"已导出：{page.parent.name}")
            print(f"报告：{page}",flush=True)
            if not webbrowser.open(page.as_uri()):
                self.status.set(f"请手工打开 {page}")
        except Exception as error:
            self.status.set(f"导出失败：{error}")

    def close(self):
        self.closed=True
        self.pause()
        self.pool.shutdown(wait=False,cancel_futures=True)
        self.root.destroy()

def main():
    root=tk.Tk()
    Workbench(root)
    root.mainloop()
