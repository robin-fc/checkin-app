"""
打卡桌面应用
------------
左侧：一个醒目的「打卡」按钮，点击记录当前日期时间。
右侧：当月打卡日历，自动标记已打 / 未打。
数据：以 JSON 文件保存在用户目录下，跨启动保留。
运行：python checkin_app.py      （双击本文件亦可，若已关联 Python）
打包：pyinstaller --onefile --windowed checkin_app.py
"""

import json
import os
import calendar
import tkinter as tk
from tkinter import messagebox
from datetime import datetime, date, timedelta
from time import sleep


# ----------------------------------------------------------------------------
# 数据存储
# ----------------------------------------------------------------------------
def _data_dir():
    """存放打卡记录的目录（用户配置目录下的 dingk）。"""
    base = os.path.join(os.path.expanduser("~"), ".dingk")
    os.makedirs(base, exist_ok=True)
    return base


def _data_file():
    return os.path.join(_data_dir(), "checkins.json")


def load_records():
    """返回 { 'YYYY-MM-DD': [HH:MM:SS, ...] } —— 每天可记录多次打卡时间。"""
    path = _data_file()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_records(records):
    path = _data_file()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


# ----------------------------------------------------------------------------
# 颜色
# ----------------------------------------------------------------------------
C_BG        = "#f6f8fc"
C_CARD      = "#ffffff"
C_CHECK_IN  = "#2f6df6"   # 主按钮蓝
C_CHECKED   = "#22a06b"   # 已打绿
C_TODAY     = "#ffb020"   # 今天黄
C_MISS      = "#e2e6ee"   # 未打灰
C_TEXT      = "#1a2033"
C_SUB       = "#6b7280"


class CheckinApp:
    def __init__(self, root):
        self.root = root
        self.records = load_records()
        self.year, self.month = date.today().year, date.today().month
        self.selected_day = None  # 选中的日期 key，用于展示当天打卡明细

        root.title("打卡")
        root.configure(bg=C_BG)
        root.geometry("920x560")
        root.minsize(760, 460)

        self._build()

    # ------------------------------------------------------------------
    def _build(self):
        top = tk.Frame(self.root, bg=C_BG)
        top.pack(fill="x", padx=24, pady=(20, 8))
        tk.Label(
            top, text="打卡", font=("Microsoft YaHei UI", 22, "bold"),
            bg=C_BG, fg=C_TEXT,
        ).pack(side="left")
        self.title_lbl = tk.Label(
            top, text="", font=("Microsoft YaHei UI", 11), bg=C_BG, fg=C_SUB,
        )
        self.title_lbl.pack(side="right")

        # 左右两栏
        body = tk.Frame(self.root, bg=C_BG)
        body.pack(fill="both", expand=True, padx=24, pady=8)
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(0, weight=1)

        self._build_left(body)
        self._build_right(body)
        self._update_header()

    # ------------------------------------------------------------------
    def _build_left(self, parent):
        card = tk.Frame(parent, bg=C_CARD, bd=0, highlightbackground="#e5e8ef",
                        highlightthickness=1)
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 16))

        inner = tk.Frame(card, bg=C_CARD)
        inner.pack(fill="both", expand=True, pady=28, padx=24)

        self.now_lbl = tk.Label(
            inner, text="", font=("Microsoft YaHei UI", 13), bg=C_CARD, fg=C_SUB,
        )
        self.now_lbl.pack(anchor="center", pady=(0, 6))

        self.btn = tk.Canvas(inner, width=240, height=240, bg=C_CARD,
                             highlightthickness=0, cursor="hand2")
        self.btn.pack(anchor="center")

        # 大圆按钮
        r = 112
        self.btn.create_oval(8, 8, 8 + 2 * r, 8 + 2 * r,
                             outline=C_CHECK_IN, width=4)
        self.btn.create_oval(16, 16, 16 + 2 * (r - 8), 16 + 2 * (r - 8),
                             fill=C_CHECK_IN, outline="")
        cx, cy = 120, 104
        self.btn.create_text(cx, cy, text="打卡", fill="white",
                             font=("Microsoft YaHei UI", 30, "bold"))
        self.btn.create_text(cx, cy + 42, text="点击记录今天", fill="#dbe7ff",
                             font=("Microsoft YaHei UI", 12))
        self.btn.bind("<Button-1>", lambda _e: self.do_check_in())

        self.last_lbl = tk.Label(
            inner, text="", font=("Microsoft YaHei UI", 11), bg=C_CARD, fg=C_SUB,
        )
        self.last_lbl.pack(anchor="center", pady=(10, 0))
        self._refresh_now()

    # ------------------------------------------------------------------
    def _build_right(self, parent):
        card = tk.Frame(parent, bg=C_CARD, bd=0, highlightbackground="#e5e8ef",
                        highlightthickness=1)
        card.grid(row=0, column=1, sticky="nsew")

        head = tk.Frame(card, bg=C_CARD)
        head.pack(fill="x", padx=18, pady=(16, 8))
        self.cal_title = tk.Label(head, text="", font=("Microsoft YaHei UI", 14, "bold"),
                                  bg=C_CARD, fg=C_TEXT)
        self.cal_title.pack(side="left")
        self._nav(head)

        self.cal_canvas = tk.Canvas(card, bg=C_CARD, highlightthickness=0,
                                     cursor="arrow")
        self.cal_canvas.pack(fill="both", expand=True, padx=14, pady=(4, 8))

        # 点击某天的明细列表
        self.detail_lbl = tk.Label(card, text="点击日历中的某天，查看当天打卡时间",
                                   font=("Microsoft YaHei UI", 11), bg=C_CARD,
                                   fg=C_SUB, justify="left")
        self.detail_lbl.pack(fill="x", padx=20, pady=(0, 6), anchor="w")
        self.detail_frame = tk.Frame(card, bg=C_CARD)
        self.detail_frame.pack(fill="x", padx=20)

        self._legend(card)

        # 首次布局后再绘制：canvas 此时还没有真实宽度
        self.cal_canvas.pack_forget()
        self.cal_canvas.bind("<Configure>", self._on_canvas_configure)
        self._initial_draw_done = False
        self.cal_canvas.pack(fill="both", expand=True, padx=14, pady=(4, 8))
        self.root.update_idletasks()
        self._draw_calendar()
        self._update_detail()

    def _nav(self, head):
        prev = tk.Button(head, text="◀", command=self.prev_month, bd=0,
                         bg=C_CARD, fg=C_SUB, relief="flat",
                         font=("Segoe UI", 12), cursor="hand2")
        prev.pack(side="right", padx=(6, 0))
        nxt = tk.Button(head, text="▶", command=self.next_month, bd=0,
                        bg=C_CARD, fg=C_SUB, relief="flat",
                        font=("Segoe UI", 12), cursor="hand2")
        nxt.pack(side="right")

    def _legend(self, card):
        lg = tk.Frame(card, bg=C_CARD)
        lg.pack(fill="x", padx=18, pady=(0, 14))
        for color, txt in [(C_CHECKED, "已打"), (C_TODAY, "今天"), (C_MISS, "未打")]:
            chip = tk.Frame(lg, bg=color, width=12, height=12,
                            highlightbackground="#e5e8ef", highlightthickness=1)
            chip.pack(side="left", padx=(0, 6))
            tk.Label(lg, text=txt, bg=C_CARD, fg=C_SUB,
                     font=("Microsoft YaHei UI", 10)).pack(side="left", padx=(0, 14))

    # ------------------------------------------------------------------
    def _on_canvas_configure(self, _evt):
        """窗口/日历区域尺寸变化时重绘，确保按真实宽度排版。"""
        if not self._initial_draw_done:
            self._initial_draw_done = True
        self._draw_calendar()

    def _draw_calendar(self):
        c = self.cal_canvas
        c.delete("all")
        w = max(c.winfo_width(), 320)
        h = max(c.winfo_height(), 260)

        self.cal_title.config(
            text=f"{self.year} 年 {self.month} 月"
        )

        # 星期标题
        names = ["一", "二", "三", "四", "五", "六", "日"]
        cols = 7
        row0, colw = 24, w / cols
        for i, n in enumerate(names):
            c.create_text(colw * (i + 0.5), row0, text=n, fill=C_SUB,
                          font=("Microsoft YaHei UI", 11, "bold"))

        cal = calendar.Calendar(firstweekday=0)  # 周一为每周第一天
        weeks = cal.monthdayscalendar(self.year, self.month)
        top = 52
        avail = h - top - 6
        cell_h = max(40, avail / max(len(weeks), 5))

        today_str = date.today().isoformat()
        for wi, week in enumerate(weeks):
            for di, day in enumerate(week):
                if day == 0:
                    continue
                key = f"{self.year:04d}-{self.month:02d}-{day:02d}"
                checked = key in self.records
                is_today = key == today_str
                fill = C_CHECKED if checked else (C_TODAY if is_today else C_MISS)
                tcol = "white" if checked else C_TEXT

                x0 = colw * di + 4
                x1 = colw * (di + 1) - 4
                y0 = top + cell_h * wi + 4
                y1 = top + cell_h * (wi + 1) - 4

                if key == self.selected_day:
                    c.create_rectangle(x0, y0, x1, y1, fill="white",
                                       outline=C_CHECK_IN, width=3)
                    x0, x1, y0, y1 = x0 + 5, x1 - 5, y0 + 5, y1 - 5

                c.create_rectangle(x0, y0, x1, y1, fill=fill, outline="",
                                   width=0, tags=("day", key))
                c.create_text((x0 + x1) / 2, (y0 + y1) / 2 - 8, text=str(day),
                               fill=tcol, font=("Microsoft YaHei UI", 14, "bold"),
                               tags=("day", key))
                c.create_text((x0 + x1) / 2, (y0 + y1) / 2 + 14,
                              text=("✔" if checked else ""), fill=tcol,
                              font=("Microsoft YaHei UI", 11), tags=("day", key))
        c.tag_bind("day", "<Button-1>", self._on_day_click)

    def _on_day_click(self, event):
        """点击某天 → 选中并展示当天全部打卡时间。"""
        for wid in self.cal_canvas.find_overlapping(event.x1, event.y1,
                                                     event.x2, event.y2):
            for t in self.cal_canvas.gettags(wid):
                if t != "day" and t[:4].isdigit() and t[4] == "-" and t[7] == "-":
                    self.selected_day = t
                    self._draw_calendar()
                    self._update_detail()
                    return

    def _update_detail(self):
        if not self.selected_day:
            self.detail_lbl.config(
                text="点击日历中的某天，查看当天打卡时间", fg=C_SUB)
            for w in self.detail_frame.winfo_children():
                w.destroy()
            return
        times = self.records.get(self.selected_day, [])
        d = datetime.strptime(self.selected_day, "%Y-%m-%d").date()
        if times:
            self.detail_lbl.config(text=f"{d} · 共 {len(times)} 次打卡",
                                   fg=C_CHECK_IN)
        else:
            self.detail_lbl.config(text=f"{d} · 当天未打卡", fg=C_SUB)
        for w in self.detail_frame.winfo_children():
            w.destroy()
        for i, t in enumerate(times):
            tk.Label(
                self.detail_frame, text=f"  {i + 1}.  {t}",
                font=("Microsoft YaHei UI", 11), bg=C_CARD, fg=C_TEXT,
                anchor="w",
            ).pack(fill="x", pady=1)

    # ------------------------------------------------------------------
    def prev_month(self):
        self.month -= 1
        if self.month < 1:
            self.month, self.year = 12, self.year - 1
        self._draw_calendar()

    def next_month(self):
        self.month += 1
        if self.month > 12:
            self.month, self.year = 1, self.year + 1
        self._draw_calendar()

    # ------------------------------------------------------------------
    def do_check_in(self):
        now = datetime.now()
        key = now.date().isoformat()
        self.records.setdefault(key, []).append(now.strftime("%H:%M:%S"))
        save_records(self.records)

        if key == date.today().isoformat():
            self.year, self.month = now.year, now.month
        self.selected_day = key
        self._draw_calendar()
        self._update_detail()
        self._update_header()

        # 按钮按压反馈
        for i in range(1, 7):
            self.btn.coords(
                "press", 16, 16, 16 + 2 * (104 - i), 16 + 2 * (104 - i)
            )
            sleep(0.02)
        for i in range(6, -1, -1):
            self.btn.coords(
                "press", 16, 16, 16 + 2 * (104 - i), 16 + 2 * (104 - i)
            )
            sleep(0.02)

        if not messagebox.askyesno(
            "打卡成功",
            f"{key} 打卡成功\n本次记录 {self.records[key][-1]}\n\n"
            f"是否继续？（一天可打多次）",
        ):
            pass

    # ------------------------------------------------------------------
    def _refresh_now(self):
        t = datetime.now()
        self.now_lbl.config(text=t.strftime("%Y-%m-%d  %H:%M:%S"))
        self.root.after(1000, self._refresh_now)

    def _update_header(self):
        today = date.today().isoformat()
        streak = self._streak()
        self.title_lbl.config(
            text=f"连续 {streak} 天 · 本月 {self._month_count(self.year, self.month)} 天打卡"
        )
        self.last_lbl.config(
            text=f"今天已打 {len(self.records.get(today, []))} 次"
        )

    def _streak(self):
        """从今天起往回数的连续打卡天数（今天未打则从昨天算）。"""
        d = date.today()
        if d.isoformat() not in self.records:
            d -= timedelta(days=1)
        n = 0
        while d.isoformat() in self.records:
            n += 1
            d -= timedelta(days=1)
        return n

    def _month_count(self, y, m):
        return sum(1 for k in self.records if k.startswith(f"{y:04d}-{m:02d}"))


def main():
    root = tk.Tk()
    CheckinApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
