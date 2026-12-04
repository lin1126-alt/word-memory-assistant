"""学习统计页：概览数字 + 复习量柱状图 + 记忆等级分布。"""

import tkinter as tk

from charts import BarChart, RankChart
from scheduler import LEVEL_LABELS
from theme import (BG, CARD, BORDER, MUTED, TEXT, PRIMARY, GREEN, AMBER,
                   F_TITLE, F_SMALL, F_NUM, F_HEAD)
from widgets import Card


class StatCard(tk.Frame):
    """顶部的一个数字概览卡片。"""

    def __init__(self, parent, title, color=TEXT):
        super().__init__(parent, bg=CARD, highlightthickness=1,
                         highlightbackground=BORDER)
        tk.Label(self, text=title, bg=CARD, fg=MUTED,
                 font=F_SMALL).pack(anchor="w", padx=16, pady=(13, 0))
        self.value_label = tk.Label(self, text="0", bg=CARD, fg=color,
                                    font=F_NUM)
        self.value_label.pack(anchor="w", padx=16, pady=(2, 0))
        self.hint_label = tk.Label(self, text="", bg=CARD, fg=MUTED,
                                   font=F_SMALL)
        self.hint_label.pack(anchor="w", padx=16, pady=(0, 12))

    def set(self, value, hint=""):
        self.value_label.config(text=str(value))
        self.hint_label.config(text=hint)


class StatsFrame(tk.Frame):

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self._build()

    def _build(self):
        inner = tk.Frame(self, bg=BG)
        inner.pack(fill="both", expand=True, padx=30, pady=22)
        inner.columnconfigure(0, weight=1)
        inner.columnconfigure(1, weight=1)
        inner.columnconfigure(2, weight=1)
        inner.columnconfigure(3, weight=1)

        header = tk.Frame(inner, bg=BG)
        header.grid(row=0, column=0, columnspan=4, sticky="we")
        tk.Label(header, text="学习统计", bg=BG, fg=TEXT,
                 font=F_TITLE).pack(side="left")
        self.today_label = tk.Label(header, text="", bg=BG, fg=MUTED,
                                   font=F_SMALL)
        self.today_label.pack(side="right")

        self.card_total = StatCard(inner, "词库总量", PRIMARY)
        self.card_reviewed = StatCard(inner, "今日已复习", TEXT)
        self.card_accuracy = StatCard(inner, "今日正确率", GREEN)
        self.card_due = StatCard(inner, "待复习", AMBER)
        for i, card in enumerate((self.card_total, self.card_reviewed,
                                  self.card_accuracy, self.card_due)):
            card.grid(row=1, column=i, sticky="nsew",
                      padx=(0 if i == 0 else 10, 0), pady=(14, 14))

        chart_card = Card(inner)
        chart_card.grid(row=2, column=0, columnspan=4, sticky="nsew")
        tk.Label(chart_card, text="最近 7 天复习量", bg=CARD, fg=TEXT,
                 font=F_HEAD).pack(anchor="w", padx=18, pady=(14, 0))
        self.bar_chart = BarChart(chart_card)
        self.bar_chart.pack(fill="both", expand=True, padx=8, pady=(4, 10))

        rank_card = Card(inner)
        rank_card.grid(row=3, column=0, columnspan=4, sticky="nsew", pady=(12, 0))
        head = tk.Frame(rank_card, bg=CARD)
        head.pack(fill="x", padx=18, pady=(14, 0))
        tk.Label(head, text="记忆等级分布", bg=CARD, fg=TEXT,
                 font=F_HEAD).pack(side="left")
        tk.Label(head, text="等级越高，复习间隔越长", bg=CARD, fg=MUTED,
                 font=F_SMALL).pack(side="right")
        self.rank_chart = RankChart(rank_card)
        self.rank_chart.pack(fill="both", expand=True, padx=14, pady=(6, 12))

        inner.rowconfigure(2, weight=3)
        inner.rowconfigure(3, weight=2)

    def on_show(self):
        self.refresh()

    def refresh(self):
        from datetime import date
        stats = self.db.today_stats()
        self.today_label.config(text="统计截至 %s" % date.today().strftime("%Y-%m-%d"))

        self.card_total.set(stats["total"], "累计收录单词")
        self.card_reviewed.set(stats["reviewed"], "答对 %d 次" % stats["right"])
        self.card_accuracy.set("%.0f%%" % stats["accuracy"],
                               "基于今日 %d 次作答" % stats["reviewed"])
        self.card_due.set(stats["due_review"], "按记忆曲线到期")

        self.bar_chart.set_data(self.db.last_days(7))
        self.rank_chart.set_data(
            [(LEVEL_LABELS[lv], count)
             for lv, count in self.db.level_distribution()])
