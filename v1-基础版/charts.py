"""用 Canvas 手绘图表，避免引入 matplotlib 等第三方依赖。"""

import tkinter as tk

from theme import CARD, GRID, MUTED, PRIMARY, BORDER, TEXT, FONT


def round_rect(canvas, x1, y1, x2, y2, r=6, **kwargs):
    """在 Canvas 上画圆角矩形（用平滑多边形近似）。"""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class BarChart(tk.Canvas):
    """竖向柱状图，用于展示最近几天的复习量。"""

    def __init__(self, parent, height=200, **kwargs):
        super().__init__(parent, bg=CARD, highlightthickness=0,
                         height=height, **kwargs)
        self.data = []          # [(标签, 数量), ...]
        self.bind("<Configure>", lambda e: self.render())

    def set_data(self, data):
        self.data = list(data)
        self.render()

    def _nice_step(self, max_value):
        """把峰值向上取整，让纵轴刻度是整齐的数字。"""
        if max_value <= 4:
            return 1
        raw = max_value / 4.0
        magnitude = 1
        while magnitude * 10 < raw:
            magnitude *= 10
        for factor in (1, 2, 5, 10):
            step = magnitude * factor
            if step >= raw:
                return step
        return magnitude * 10

    def render(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return

        if not self.data:
            self.create_text(w / 2, h / 2, text="暂无复习记录",
                             fill=MUTED, font=(FONT, 11))
            return

        values = [v for _, v in self.data]
        step = self._nice_step(max(values) if values else 1)
        top_value = step * 4

        left, right, top, bottom = 42, 14, 18, 28
        plot_w = w - left - right
        plot_h = h - top - bottom
        base_y = top + plot_h

        # 网格线与纵轴刻度
        for i in range(5):
            y = base_y - plot_h * i / 4.0
            self.create_line(left, y, w - right, y, fill=GRID)
            self.create_text(left - 8, y, text=str(step * i), anchor="e",
                             fill=MUTED, font=(FONT, 9))

        n = len(self.data)
        slot = plot_w / float(n)
        bar_w = min(34, slot * 0.46)
        last_index = n - 1

        for i, (label, value) in enumerate(self.data):
            cx = left + slot * (i + 0.5)
            bar_h = plot_h * (value / float(top_value))
            color = PRIMARY if (i == last_index and value > 0) else "#A9C4F5"
            if value <= 0:
                round_rect(self, cx - bar_w / 2, base_y - 3,
                           cx + bar_w / 2, base_y, r=2, fill=BORDER, outline="")
            else:
                round_rect(self, cx - bar_w / 2, base_y - bar_h,
                           cx + bar_w / 2, base_y, r=5, fill=color, outline="")
                self.create_text(cx, base_y - bar_h - 10, text=str(value),
                                 fill=TEXT, font=(FONT, 9, "bold"))

            self.create_text(cx, base_y + 12, text=label, fill=MUTED,
                             font=(FONT, 9))


class RankChart(tk.Canvas):
    """横向条形图，用于展示各记忆等级的单词分布。"""

    def __init__(self, parent, height=165, **kwargs):
        super().__init__(parent, bg=CARD, highlightthickness=0,
                         height=height, **kwargs)
        self.data = []          # [(标签, 数量), ...]
        self.bind("<Configure>", lambda e: self.render())

    def set_data(self, data):
        self.data = list(data)
        self.render()

    def render(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 80 or h < 40 or not self.data:
            return

        label_w = 62
        value_w = 34
        row_h = min(24, (h - 8) / float(len(self.data)))
        bar_max = w - label_w - value_w - 12
        max_value = max(v for _, v in self.data) or 1

        for i, (label, value) in enumerate(self.data):
            cy = 4 + row_h * i + row_h / 2
            self.create_text(4, cy, text=label, anchor="w", fill=TEXT,
                             font=(FONT, 9))
            bar_h = max(6, row_h - 9)
            round_rect(self, label_w, cy - bar_h / 2, label_w + bar_max,
                       cy + bar_h / 2, r=bar_h / 2, fill="#F1F4F9", outline="")
            if value > 0:
                width = max(bar_h, bar_max * value / float(max_value))
                round_rect(self, label_w, cy - bar_h / 2, label_w + width,
                           cy + bar_h / 2, r=bar_h / 2, fill=PRIMARY, outline="")
            self.create_text(w - 6, cy, text=str(value), anchor="e",
                             fill=MUTED, font=(FONT, 9))


class ProgressBar(tk.Canvas):
    """细长圆角进度条，学习页顶部显示本轮进度。"""

    def __init__(self, parent, height=8, **kwargs):
        super().__init__(parent, bg=CARD, highlightthickness=0,
                         height=height, **kwargs)
        self.ratio = 0.0
        self.bind("<Configure>", lambda e: self.render())

    def set_ratio(self, ratio):
        self.ratio = max(0.0, min(1.0, ratio))
        self.render()

    def render(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 10:
            return
        round_rect(self, 0, 0, w, h, r=h / 2, fill="#E9EEF7", outline="")
        if self.ratio > 0:
            round_rect(self, 0, 0, max(h, w * self.ratio), h, r=h / 2,
                       fill=PRIMARY, outline="")
