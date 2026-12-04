"""学习统计页：概览数字 + 复习量柱状图 + 正确率环形图 + 等级分布。"""

import tkinter as tk
from datetime import date

from charts import BarChart, LevelBars, Ring
from dpi import px
from theme import (BG, SURFACE, TEXT, TEXT_2, TEXT_3, PRIMARY, PRIMARY_SOFT,
                   GREEN, AMBER, F_H1, F_H2, F_SMALL, F_NUM, font)
from widgets import Card, Centered, Pill


class StatCard(Card):
    """顶部概览小卡片。"""

    def __init__(self, parent, title, color=TEXT):
        super().__init__(parent, radius=14, pad=14, height=112)
        body = self.body
        tk.Label(body, text=title, bg=SURFACE, fg=TEXT_3,
                 font=F_SMALL).pack(anchor="w")
        self.value_label = tk.Label(body, text="0", bg=SURFACE, fg=color,
                                    font=F_NUM)
        self.value_label.pack(anchor="w", pady=(px(2), 0))
        self.hint_label = tk.Label(body, text="", bg=SURFACE, fg=TEXT_3,
                                   font=font(10))
        self.hint_label.pack(anchor="w")

    def set(self, value, hint=""):
        self.value_label.config(text=str(value))
        self.hint_label.config(text=hint)


class StatsPage(tk.Frame):

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self.book_id = self.db.current_book_id()
        self._build()

    def _build(self):
        holder = Centered(self, 920)
        holder.pack(fill="both", expand=True)
        wrap = tk.Frame(holder.inner, bg=BG)
        wrap.pack(fill="both", expand=True, padx=px(28), pady=px(22))

        header = tk.Frame(wrap, bg=BG)
        header.pack(fill="x")
        titles = tk.Frame(header, bg=BG)
        titles.pack(side="left", anchor="w")
        tk.Label(titles, text="学习统计", bg=BG, fg=TEXT,
                 font=F_H1).pack(anchor="w")
        tk.Label(titles, text="数据实时来自本地数据库", bg=BG, fg=TEXT_3,
                 font=F_SMALL).pack(anchor="w", pady=(px(4), 0))
        self.date_pill = Pill(header, text="", fg=PRIMARY, bg=PRIMARY_SOFT)
        self.date_pill.pack(side="right", anchor="e", pady=(px(8), 0))

        cards = tk.Frame(wrap, bg=BG)
        cards.pack(fill="x", pady=(px(16), px(14)))
        for i in range(4):
            cards.columnconfigure(i, weight=1)

        self.card_total = StatCard(cards, "词库总量", PRIMARY)
        self.card_reviewed = StatCard(cards, "今日已复习", TEXT)
        self.card_accuracy = StatCard(cards, "今日正确率", GREEN)
        self.card_due = StatCard(cards, "待复习", AMBER)
        for i, card in enumerate((self.card_total, self.card_reviewed,
                                  self.card_accuracy, self.card_due)):
            card.grid(row=0, column=i, sticky="nsew",
                      padx=(0 if i == 0 else px(12), 0))

        mid = tk.Frame(wrap, bg=BG, height=px(212))
        mid.pack(fill="x")
        mid.pack_propagate(False)

        chart_card = Card(mid, radius=16, pad=16)
        chart_card.pack(side="left", fill="both", expand=True)
        tk.Label(chart_card.body, text="最近 7 天复习量", bg=SURFACE, fg=TEXT,
                 font=F_H2).pack(anchor="w")
        self.bar = BarChart(chart_card.body, height=150)
        self.bar.pack(fill="both", expand=True, pady=(px(6), 0))

        ring_wrap = tk.Frame(mid, bg=BG, width=px(252))
        ring_wrap.pack(side="left", fill="y", padx=(px(14), 0))
        ring_wrap.pack_propagate(False)
        ring_card = Card(ring_wrap, radius=16, pad=16)
        ring_card.pack(fill="both", expand=True)
        tk.Label(ring_card.body, text="今日正确率", bg=SURFACE, fg=TEXT,
                 font=F_H2).pack(anchor="w")
        self.ring = Ring(ring_card.body, thickness=12)
        self.ring.pack(fill="both", expand=True, pady=(px(4), 0))

        rank_card = Card(wrap, radius=16, pad=16)
        rank_card.pack(fill="both", expand=True, pady=(px(14), 0))
        head = tk.Frame(rank_card.body, bg=SURFACE)
        head.pack(fill="x")
        tk.Label(head, text="记忆等级分布", bg=SURFACE, fg=TEXT,
                 font=F_H2).pack(side="left")
        tk.Label(head, text="等级越高，复习间隔越长", bg=SURFACE, fg=TEXT_3,
                 font=F_SMALL).pack(side="right")
        self.levels = LevelBars(rank_card.body, height=120)
        self.levels.pack(fill="both", expand=True, pady=(px(6), 0))

    def on_show(self):
        self.refresh()

    def refresh(self):
        stats = self.db.today_stats()
        self.date_pill.set_text("统计截至 %s" % date.today().strftime("%m-%d"))

        self.card_total.set(stats["total"], "累计收录")
        self.card_reviewed.set(stats["reviewed"], "答对 %d 次" % stats["right"])
        self.card_accuracy.set("%.0f%%" % stats["accuracy"],
                               "共 %d 次作答" % stats["reviewed"])
        self.card_due.set(stats["due_review"], "按曲线到期")

        self.bar.set_data(self.db.last_days(7, self.book_id))
        self.ring.set_value(
            stats["accuracy"] / 100.0, "%.0f%%" % stats["accuracy"],
            "答对 %d / %d" % (stats["right"], stats["reviewed"]))

        from scheduler import LEVEL_LABELS
        self.levels.set_data([(LEVEL_LABELS[lv], count)
                              for lv, count in self.db.level_distribution(self.book_id)])
