"""v2 图表组件：环形进度、圆角柱状图、等级分布、记忆阶段点。"""

import tkinter as tk

from dpi import px
from theme import (SURFACE, GRID, BORDER, TEXT, TEXT_2, TEXT_3, PRIMARY,
                   PRIMARY_SOFT, F_TINY, F_SMALL, F_NUM, font, font_en)
from widgets import round_rect


class Ring(tk.Canvas):
    """环形进度，用于展示今日正确率。"""

    def __init__(self, parent, size=150, thickness=13, **kwargs):
        super().__init__(parent, bg=SURFACE, highlightthickness=0, bd=0,
                         width=1, height=px(size), **kwargs)
        self.ratio = 0.0
        self.main_text = "0%"
        self.sub_text = ""
        self.thickness = px(thickness)
        self.bind("<Configure>", lambda e: self.render())

    def set_value(self, ratio, main_text, sub_text=""):
        self.ratio = max(0.0, min(1.0, ratio))
        self.main_text = main_text
        self.sub_text = sub_text
        self.render()

    def render(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20 or h < 20:
            return
        s = min(w, h)
        pad = self.thickness / 2 + px(2)
        box = (pad, pad, s - pad, s - pad)
        off_x = (w - s) / 2

        def arc(start, extent, color):
            self.create_arc(box[0] + off_x, box[1], box[2] + off_x, box[3],
                            start=start, extent=extent, style="arc",
                            outline=color, width=self.thickness)

        arc(90, -359.9, "#EFF3FA")
        if self.ratio > 0.001:
            arc(90, -359.9 * self.ratio, PRIMARY)

        self.create_text(w / 2, h / 2 - px(7), text=self.main_text,
                         fill=TEXT, font=font_en(24, True))
        if self.sub_text:
            self.create_text(w / 2, h / 2 + px(17), text=self.sub_text,
                             fill=TEXT_3, font=F_TINY)


class BarChart(tk.Canvas):
    """最近几天复习量。柱顶显示数值，最后一根高亮。"""

    def __init__(self, parent, height=190, **kwargs):
        super().__init__(parent, bg=SURFACE, highlightthickness=0, bd=0,
                         width=1, height=px(height), **kwargs)
        self.data = []
        self.bind("<Configure>", lambda e: self.render())

    def set_data(self, data):
        self.data = list(data)
        self.render()

    @staticmethod
    def _nice_step(max_value):
        if max_value <= 4:
            return 1
        raw = max_value / 4.0
        magnitude = 1
        while magnitude * 10 < raw:
            magnitude *= 10
        for factor in (1, 2, 5, 10):
            if magnitude * factor >= raw:
                return magnitude * factor
        return magnitude * 10

    def render(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        if not self.data:
            self.create_text(w / 2, h / 2, text="暂无复习记录", fill=TEXT_3,
                             font=F_SMALL)
            return

        values = [v for _, v in self.data]
        step = self._nice_step(max(values) if values else 1)
        top_value = step * 4

        left, right, top, bottom = px(34), px(8), px(22), px(26)
        plot_w = w - left - right
        plot_h = h - top - bottom
        base_y = top + plot_h

        for i in range(5):
            y = base_y - plot_h * i / 4.0
            self.create_line(left, y, w - right, y,
                             fill=GRID if i else BORDER)
            self.create_text(left - px(8), y, text=str(step * i), anchor="e",
                             fill=TEXT_3, font=F_TINY)

        n = len(self.data)
        slot = plot_w / float(n)
        bar_w = min(px(30), slot * 0.42)

        for i, (label, value) in enumerate(self.data):
            cx = left + slot * (i + 0.5)
            is_last = i == n - 1
            if value <= 0:
                round_rect(self, cx - bar_w / 2, base_y - px(3),
                           cx + bar_w / 2, base_y, px(3), fill=GRID,
                           outline="")
            else:
                bar_h = plot_h * (value / float(top_value))
                color = PRIMARY if is_last else "#BFD0FF"
                round_rect(self, cx - bar_w / 2, base_y - bar_h,
                           cx + bar_w / 2, base_y, px(5), fill=color,
                           outline="")
                self.create_text(cx, base_y - bar_h - px(10), text=str(value),
                                 fill=TEXT if is_last else TEXT_2,
                                 font=font_en(10, True))
            self.create_text(cx, base_y + px(14), text=label,
                             fill=TEXT_2 if is_last else TEXT_3, font=F_TINY)


class LevelBars(tk.Canvas):
    """记忆等级分布：横向条形。"""

    def __init__(self, parent, height=170, **kwargs):
        super().__init__(parent, bg=SURFACE, highlightthickness=0, bd=0,
                         width=1, height=px(height), **kwargs)
        self.data = []
        self.bind("<Configure>", lambda e: self.render())

    def set_data(self, data):
        self.data = list(data)
        self.render()

    def render(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 80 or h < 40 or not self.data:
            return

        label_w = px(58)
        value_w = px(30)
        row_h = min(px(23), (h - px(6)) / float(len(self.data)))
        bar_max = w - label_w - value_w - px(10)
        max_value = max(v for _, v in self.data) or 1

        for i, (label, value) in enumerate(self.data):
            cy = px(3) + row_h * i + row_h / 2
            self.create_text(px(2), cy, text=label, anchor="w", fill=TEXT_2,
                             font=F_TINY)
            bar_h = max(px(5), row_h - px(8))
            round_rect(self, label_w, cy - bar_h / 2, label_w + bar_max,
                       cy + bar_h / 2, bar_h / 2, fill="#F2F5FB", outline="")
            if value > 0:
                width = max(bar_h, bar_max * value / float(max_value))
                round_rect(self, label_w, cy - bar_h / 2, label_w + width,
                           cy + bar_h / 2, bar_h / 2, fill=PRIMARY,
                           outline="")
            self.create_text(w - px(4), cy, text=str(value), anchor="e",
                             fill=TEXT_2, font=font_en(10, True))


class StageDots(tk.Canvas):
    """记忆阶段：7 个小圆点，点亮表示当前等级。"""

    def __init__(self, parent, count=7, **kwargs):
        self.count = count
        self.level = 0
        dot = px(7)
        gap = px(6)
        super().__init__(parent, bg=SURFACE, highlightthickness=0, bd=0,
                         width=count * dot + (count - 1) * gap,
                         height=dot + px(4), **kwargs)
        self.bind("<Configure>", lambda e: self.render())

    def set_level(self, level):
        self.level = max(0, min(level, self.count))
        self.render()

    def render(self):
        self.delete("all")
        h = self.winfo_height()
        dot = px(8)
        gap = px(5)
        cy = h / 2
        for i in range(self.count):
            cx = i * (dot + gap) + dot / 2
            if i < self.level:
                fill = PRIMARY
            else:
                fill = "#DCE3F1"
            outline = ""
            self.create_oval(cx - dot / 2, cy - dot / 2, cx + dot / 2,
                             cy + dot / 2, fill=fill, outline=outline)


class ThinProgress(tk.Canvas):
    """页面顶部的一行细进度条。"""

    def __init__(self, parent, height=6, **kwargs):
        super().__init__(parent, bg=SURFACE, highlightthickness=0, bd=0,
                         width=1, height=px(height), **kwargs)
        self.ratio = 0.0
        self.bind("<Configure>", lambda e: self.render())

    def set_ratio(self, ratio):
        self.ratio = max(0.0, min(1.0, ratio))
        self.render()

    def render(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        round_rect(self, 0, 0, w, h, h / 2, fill="#EDF1F9", outline="")
        if self.ratio > 0:
            round_rect(self, 0, 0, max(h, w * self.ratio), h, h / 2,
                       fill=PRIMARY, outline="")
        else:
            round_rect(self, 0, 0, h, h, h / 2, fill="#CFDAEC", outline="")
