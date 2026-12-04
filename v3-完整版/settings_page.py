"""设置页：每日新词量、每日复习上限、数据管理。"""

import tkinter as tk
from tkinter import messagebox

from dpi import px
from theme import (BG, SURFACE, TEXT, TEXT_2, TEXT_3, BORDER, RED, F_H1,
                   F_H2, F_SMALL, font)
from widgets import Button, Card, Centered


class Stepper(tk.Frame):
    """一行设置项：左侧标题，右侧 减 / 数值 / 加。"""

    def __init__(self, parent, title, value, lo, hi, step, formatter,
                 on_change):
        super().__init__(parent, bg=SURFACE)
        self.value = value
        self.lo, self.hi, self.step = lo, hi, step
        self.formatter = formatter
        self.on_change = on_change

        tk.Label(self, text=title, bg=SURFACE, fg=TEXT,
                 font=font(13)).pack(side="left")

        right = tk.Frame(self, bg=SURFACE)
        right.pack(side="right")

        Button(right, "−", lambda: self._change(-self.step), kind="ghost",
               width=34, height=30,
               font_spec=font(14, True)).pack(side="left")
        self.value_label = tk.Label(right, text=self.formatter(value),
                                    bg=SURFACE, fg=TEXT, width=6,
                                    font=font(13, True))
        self.value_label.pack(side="left", padx=px(4))
        Button(right, "+", lambda: self._change(self.step), kind="ghost",
               width=34, height=30,
               font_spec=font(14, True)).pack(side="left")

    def _change(self, delta):
        new = max(self.lo, min(self.hi, self.value + delta))
        if new == self.value:
            return
        self.value = new
        self.value_label.config(text=self.formatter(new))
        self.on_change(new)


class SettingsPage(tk.Frame):

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self._build()

    def _build(self):
        holder = Centered(self, 920)
        holder.pack(fill="both", expand=True)
        wrap = tk.Frame(holder.inner, bg=BG)
        wrap.pack(fill="both", expand=True, padx=px(28), pady=px(22))

        header = tk.Frame(wrap, bg=BG)
        header.pack(fill="x")
        tk.Label(header, text="设置", bg=BG, fg=TEXT, font=F_H1).pack(anchor="w")
        tk.Label(header, text="修改后立即生效，第二天按新数量取词",
                 bg=BG, fg=TEXT_3, font=F_SMALL).pack(anchor="w",
                                                      pady=(px(4), 0))

        study_card = Card(wrap, radius=16, pad=20, height=176)
        study_card.pack(fill="x", pady=(px(16), 0))
        body = study_card.body
        tk.Label(body, text="学习", bg=SURFACE, fg=TEXT,
                 font=F_H2).pack(anchor="w", pady=(0, px(12)))

        Stepper(body, "每日新词量",
                self.db.get_setting_int("daily_new", 20), 5, 100, 5,
                lambda v: "%d 个" % v,
                lambda v: self._save("daily_new", v)).pack(fill="x",
                                                           pady=px(6))

        tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=px(8))

        Stepper(body, "每日复习上限",
                self.db.get_setting_int("daily_review", 60), 0, 500, 10,
                lambda v: "不限" if v == 0 else "%d 个" % v,
                lambda v: self._save("daily_review", v)).pack(fill="x",
                                                              pady=px(6))

        data_card = Card(wrap, radius=16, pad=20, height=136)
        data_card.pack(fill="x", pady=(px(14), 0))
        dbody = data_card.body
        tk.Label(dbody, text="数据", bg=SURFACE, fg=TEXT,
                 font=F_H2).pack(anchor="w", pady=(0, px(12)))

        row = tk.Frame(dbody, bg=SURFACE)
        row.pack(fill="x")
        left = tk.Frame(row, bg=SURFACE)
        left.pack(side="left")
        tk.Label(left, text="当前词书", bg=SURFACE, fg=TEXT,
                 font=font(13)).pack(anchor="w")
        self.book_label = tk.Label(left, text="", bg=SURFACE, fg=TEXT_3,
                                   font=F_SMALL)
        self.book_label.pack(anchor="w", pady=(px(3), 0))
        Button(row, "重置本书进度", self.reset_progress, kind="soft_red",
               height=34, width=132,
               font_spec=font(11, True)).pack(side="right")

        about = tk.Frame(wrap, bg=BG)
        about.pack(fill="x", pady=(px(16), 0))
        tk.Label(about, text="单词记忆助手 v3 · tkinter + SQLite · 本地离线",
                 bg=BG, fg=TEXT_3, font=F_SMALL).pack(anchor="w")

    def _save(self, key, value):
        self.db.set_setting(key, value)
        self.app._update_home()

    def on_show(self):
        book = self.db.get_book(self.db.current_book_id())
        if book:
            self.book_label.config(
                text="%s · 共 %d 词" % (book["name"],
                                       self.db.total_count(book["id"])))
        else:
            self.book_label.config(text="尚未选择词书")

    def reset_progress(self):
        book = self.db.get_book(self.db.current_book_id())
        if not book:
            return
        if not messagebox.askyesno(
                "重置进度",
                "确定把「%s」的学习进度清零吗？此操作不能撤销。"
                % book["name"], parent=self):
            return
        self.db.reset_book_progress(book["id"])
        self.on_show()
        self.app._update_home()
        messagebox.showinfo("完成", "已重置，所有单词回到新词状态。",
                            parent=self)
