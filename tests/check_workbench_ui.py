"""可选：在本机桌面测试实际 Tk 控件；python3 -m tests.check_workbench_ui。"""
from time import monotonic,sleep
import tkinter as tk
from abm.desktop.app import Workbench

def until(root,condition):
    deadline=monotonic()+6
    while monotonic()<deadline:
        root.update()
        if condition():
            return
        sleep(.015)
    raise AssertionError("控件状态没有在 6 秒内出现")

def main():
    root=tk.Tk()
    app=Workbench(root)
    try:
        until(root,lambda:bool(app.frames))
        assert app.step==0 and len(app.cases)==2
        assert app.timer is not None and "正在回放" in app.play_status.get()
        until(root,lambda:app.step>=1)
        app.play_button.invoke()
        assert app.timer is None and app.play_status.get()=="已暂停"
        app.slider.set(0)
        until(root,lambda:app.step==0)
        def canvas_text():
            return [app.map.itemcget(i,"text") for i in app.map.find_all() if app.map.type(i)=="text"]
        assert {"天山","塔克拉玛干沙漠","塔里木河"}.issubset(canvas_text())
        assert app.map.find_withtag("simulation")
        app.overlays.set(False);app.map.toggle_overlay(False)
        assert not app.map.find_withtag("simulation") and "天山" in canvas_text()
        app.overlays.set(True);app.map.toggle_overlay(True)
        app.map_box.current(1);app.map_box.event_generate("<<ComboboxSelected>>")
        until(root,lambda:"克孜尔石窟" in canvas_text() and "库木吐喇石窟" in canvas_text())
        x,y=app.map.projection.point((82.505556,41.783889))
        app.map.event_generate("<Button-1>",x=round(x),y=round(y))
        until(root,lambda:"82.50556°E" in app.geoinfo.get())
        app.play_button.invoke()
        assert app.timer is not None
        app.tabs.select(app.catalog)
        until(root,lambda:app.timer is None)
        app.catalog.query.set("Lavendulan")
        until(root,lambda:app.catalog.tree.get_children()==("lavendulan",))
        assert "不是已证实" in app.catalog.info.get("1.0","end")
        app.catalog.query.set("青金石")
        until(root,lambda:app.catalog.tree.selection()==("lapis",))
        app.catalog.map_button.invoke()
        until(root,lambda:"70.79333°E" in app.geoinfo.get() and app.map.view=="regional")
        assert app.tabs.select()==str(app.replay_tab)
        app.next_button.invoke()
        assert app.step==1
        app.play_button.invoke()
        until(root,lambda:app.step>=2)
        app.play_button.invoke()
        assert app.timer is None
        app.slider.set(32)
        until(root,lambda:app.step==32)
        app.case_box.current(1)
        app.case_box.event_generate("<<ComboboxSelected>>")
        until(root,lambda:app.step==0 and len(app.market_table.get_children())==2)
        app.values["supply"].set("test")
        app.run_button.invoke()
        assert "填写数字" in app.status.get()
        app.values["supply"].set("0")
        app.values["runs"].set("2")
        app.run_button.invoke()
        until(root,lambda:app.trial.params["supply_scale"]==0 and app.future is None)
        assert app.timer is not None
        app.slider.set(71)
        until(root,lambda:app.step==71)
        assert app.timer is None and app.play_status.get()=="回放结束"
        assert app.play_text.get()=="重播"
        app.play_button.invoke()
        assert app.step==0 and app.timer is not None
        app.play_button.invoke()
        app.auto_play.set(False)
        app.run_button.invoke()
        until(root,lambda:app.future is None and app.status.get().startswith("已算完"))
        assert app.step==0 and app.timer is None
        state=app.frames[-1]
        assert sum(state.inventory.values())==0 and sum(s["expired"] for s in state.workshops.values())>0
        assert len(app.summary.get_children())==2
        print("Tk 通过：区域与局部底图、坐标拾取、叠层开关、目录检索及矿床定位；调参、播放和库存订单。")
    finally:
        app.close()

if __name__=="__main__":
    main()
