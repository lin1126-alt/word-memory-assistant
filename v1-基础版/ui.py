"""主窗口与“今日学习”页面。"""

import tkinter as tk

from charts import ProgressBar
from db import Database
from scheduler import EbbinghausScheduler, LEVEL_LABELS
from theme import (BG, CARD, BORDER, MUTED, TEXT, SIDEBAR, SIDEBAR_HOVER,
                   SIDEBAR_TEXT, PRIMARY, GREEN, RED, FONT, FONT_EN,
                   F_TITLE, F_SMALL)
from widgets import Card, make_button


class App(tk.Tk):
    """程序主窗口：左侧导航 + 右侧页面容器。"""

    def __init__(self, db=None):
        super().__init__()
        self.db = db or Database()
        self.title("单词记忆助手 · 艾宾浩斯记忆法")
        self.geometry("1040x720")
        self.minsize(980, 680)
        self.configure(bg=BG)

        self.pages = {}
        self.current = None
        self.nav_buttons = {}

        self._init_style()
        self._build_sidebar()
        self.container = tk.Frame(self, bg=BG)
        self.container.pack(side="right", fill="both", expand=True)

        self.show_page("study")
        self.bind_all("<Key>", self._on_key)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------------------------------------------------------------- 初始化

    def _init_style(self):
        from tkinter import ttk
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Word.Treeview", background=CARD, fieldbackground=CARD,
                        foreground=TEXT, rowheight=32, borderwidth=0,
                        font=(FONT, 11))
        style.configure("Word.Treeview.Heading", font=(FONT, 10, "bold"),
                        background="#F7F9FC", foreground=MUTED,
                        relief="flat", padding=(8, 8))
        style.map("Word.Treeview.Heading", background=[("active", "#EFF3F9")])
        style.map("Word.Treeview",
                  background=[("selected", "#DCE8FF")],
                  foreground=[("selected", TEXT)])
        style.configure("Word.Vertical.TScrollbar", background="#D8DEE9",
                        troughcolor=CARD, borderwidth=0, arrowsize=12)

    def _build_sidebar(self):
        bar = tk.Frame(self, bg=SIDEBAR, width=200)
        bar.pack(side="left", fill="y")
        bar.pack_propagate(False)

        logo = tk.Frame(bar, bg=SIDEBAR)
        logo.pack(fill="x", padx=22, pady=(28, 22))
        tk.Label(logo, text="单词记忆助手", bg=SIDEBAR, fg="#FFFFFF",
                 font=(FONT, 15, "bold")).pack(anchor="w")
        tk.Label(logo, text="Ebbinghaus 记忆法", bg=SIDEBAR, fg=SIDEBAR_TEXT,
                 font=(FONT, 9)).pack(anchor="w", pady=(4, 0))

        tk.Frame(bar, bg="#2C3A4E", height=1).pack(fill="x", padx=18, pady=(0, 14))

        for key, text, hint in (("study", "今日学习", "复习到期单词"),
                                ("manage", "词库管理", "增删改与导入"),
                                ("stats", "学习统计", "曲线与分布")):
            btn = tk.Button(
                bar, text=text, command=lambda k=key: self.show_page(k),
                bg=SIDEBAR, fg=SIDEBAR_TEXT, activebackground=SIDEBAR_HOVER,
                activeforeground="#FFFFFF", relief="flat", bd=0,
                anchor="w", padx=22, pady=6, height=2, cursor="hand2",
                font=(FONT, 12), takefocus=0,
            )
            btn.pack(fill="x")
            self.nav_buttons[key] = (btn, text, hint)

        footer = tk.Frame(bar, bg=SIDEBAR)
        footer.pack(side="bottom", fill="x", padx=22, pady=18)
        self.footer_label = tk.Label(footer, text="", bg=SIDEBAR,
                                     fg=SIDEBAR_TEXT, font=(FONT, 9),
                                     justify="left", anchor="w")
        self.footer_label.pack(anchor="w")
        self._update_footer()

    def _update_footer(self):
        try:
            total = self.db.total_count()
            due = self.db.count_due_review()
            self.footer_label.config(
                text="词库 %d 词\n今日待复习 %d 词" % (total, due))
        except Exception:
            pass

    # ---------------------------------------------------------------- 页面切换

    def show_page(self, name):
        if name not in self.pages:
            from manage import ManageFrame
            from stats import StatsFrame
            classes = {"study": StudyFrame, "manage": ManageFrame,
                       "stats": StatsFrame}
            frame = classes[name](self.container, self)
            self.pages[name] = frame

        for frame in self.pages.values():
            frame.pack_forget()

        page = self.pages[name]
        page.pack(fill="both", expand=True)
        page.on_show()
        self.current = name
        self._highlight_nav(name)
        self._update_footer()

    def _highlight_nav(self, name):
        for key, (btn, text, hint) in self.nav_buttons.items():
            if key == name:
                btn.config(bg=PRIMARY, fg="#FFFFFF", text="%s\n%s" % (text, hint),
                           font=(FONT, 12, "bold"), justify="left")
            else:
                btn.config(bg=SIDEBAR, fg=SIDEBAR_TEXT, text=text,
                           font=(FONT, 12))

    # ------------------------------------------------------------------ 快捷键

    def _on_key(self, event):
        if self.current != "study":
            return None
        if event.widget.winfo_class() in ("Entry", "Text", "TEntry"):
            return None
        page = self.pages.get("study")
        if page is None:
            return None

        key = event.keysym
        if key in ("space", "Return"):
            page.reveal()
            return "break"
        if key in ("1", "KP_1", "Right"):
            page.rate(True)
            return "break"
        if key in ("2", "KP_2", "Left"):
            page.rate(False)
            return "break"
        return None

    def _on_close(self):
        self.db.close()
        self.destroy()


class StudyFrame(tk.Frame):
    """今日学习：卡片式背单词，配合艾宾浩斯调度。"""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self.queue = []
        self.index = 0
        self.total = 0
        self.right_count = 0
        self.revealed = False
        self.locked = False
        self.has_result = False
        self._build()

    # ------------------------------------------------------------------ 构建

    def _build(self):
        inner = tk.Frame(self, bg=BG)
        inner.pack(fill="both", expand=True, padx=30, pady=22)

        header = tk.Frame(inner, bg=BG)
        header.pack(fill="x")
        tk.Label(header, text="今日学习", bg=BG, fg=TEXT,
                 font=F_TITLE).pack(side="left")
        self.status_label = tk.Label(header, text="", bg=BG, fg=MUTED,
                                     font=F_SMALL)
        self.status_label.pack(side="right")

        card = Card(inner)
        card.pack(fill="both", expand=True, pady=(14, 0))

        body = tk.Frame(card, bg=CARD)
        body.pack(fill="both", expand=True, padx=46, pady=28)

        self.progress = ProgressBar(body, height=8)
        self.progress.pack(fill="x")

        meta = tk.Frame(body, bg=CARD)
        meta.pack(fill="x", pady=(9, 0))
        self.progress_label = tk.Label(meta, text="", bg=CARD, fg=MUTED,
                                       font=F_SMALL)
        self.progress_label.pack(side="left")
        self.level_label = tk.Label(meta, text="", bg=CARD, fg=MUTED,
                                    font=F_SMALL)
        self.level_label.pack(side="right")

        center = tk.Frame(body, bg=CARD)
        center.pack(fill="both", expand=True)
        center.columnconfigure(0, weight=1)
        center.rowconfigure(0, weight=1)
        center.rowconfigure(3, weight=1)
        self.word_label = tk.Label(center, text="", bg=CARD, fg=TEXT,
                                   font=(FONT_EN, 42, "bold"))
        self.word_label.grid(row=1, column=0)
        self.phonetic_label = tk.Label(center, text="", bg=CARD, fg=MUTED,
                                       font=(FONT_EN, 13))
        self.phonetic_label.grid(row=2, column=0, pady=(6, 0))

        tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=(22, 0))

        answer = tk.Frame(body, bg=CARD, height=150)
        answer.pack(fill="x")
        answer.pack_propagate(False)
        self.meaning_label = tk.Label(answer, text="", bg=CARD, fg=TEXT,
                                      font=(FONT, 19), wraplength=620,
                                      justify="center")
        self.meaning_label.pack(pady=(26, 0))
        self.example_label = tk.Label(answer, text="", bg=CARD, fg=MUTED,
                                      font=(FONT, 11), wraplength=620,
                                      justify="center")
        self.example_label.pack(pady=(10, 0))
        self.feedback_label = tk.Label(answer, text="", bg=CARD, fg=MUTED,
                                       font=(FONT, 10))
        self.feedback_label.pack(pady=(10, 0))

        footer = tk.Frame(inner, bg=BG)
        footer.pack(fill="x", pady=(16, 0))
        footer.columnconfigure(1, weight=1)

        self.reveal_btn = make_button(footer, "显示答案  空格", self.reveal)
        self.reveal_btn.grid(row=0, column=0, sticky="w")

        self.unknown_btn = make_button(footer, "不认识  2",
                                       lambda: self.rate(False), kind="soft_red")
        self.unknown_btn.grid(row=0, column=1, sticky="e", padx=(0, 10))

        self.known_btn = make_button(footer, "认识  1",
                                     lambda: self.rate(True), kind="soft_green")
        self.known_btn.grid(row=0, column=2, sticky="e")

        self.done_btn = make_button(footer, "查看学习统计",
                                    lambda: self.app.show_page("stats"),
                                    kind="ghost")
        self.done_btn.grid(row=0, column=1, sticky="e", padx=(0, 10))
        self.done_btn.grid_remove()

        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, event):
        width = max(280, event.width - 150)
        for label in (self.meaning_label, self.example_label):
            label.config(wraplength=width)

    # ---------------------------------------------------------------- 会话流程

    def on_show(self):
        if not self.queue:
            self.start_session()
        else:
            self._update_header()
            if not self.has_result:
                self._set_buttons("revealed" if self.revealed else "quiz")

    def start_session(self):
        self.queue = self.db.review_queue()
        self.index = 0
        self.right_count = 0
        self.total = len(self.queue)
        self.locked = False
        self.revealed = False
        self.has_result = False
        self._update_header()

        if not self.queue:
            self._show_empty()
        else:
            self._show_card()

    def _update_header(self):
        stats = self.db.today_stats()
        self.status_label.config(
            text="今日任务 %d 个 · 待复习 %d · 新词 %d · 词库共 %d 词"
                 % (len(self.queue), stats["due_review"],
                    stats["new_available"], stats["total"]))

    def _show_card(self):
        word = self.queue[self.index]
        self.revealed = False
        self.locked = False

        self.word_label.config(text=word["word"], font=self._fit_font(word["word"]))
        self.phonetic_label.config(text=word["phonetic"] or " ")
        self.meaning_label.config(text="先在心里默念释义，再点击下方按钮核对",
                                  fg=MUTED, font=(FONT, 15))
        self.example_label.config(text="")
        self.feedback_label.config(text="")

        level = word["level"]
        if word["total_right"] + word["total_wrong"] == 0:
            tag = "新词"
        else:
            tag = "%s · 已复习 %d 次" % (
                LEVEL_LABELS[level], word["total_right"] + word["total_wrong"])
        self.level_label.config(text=tag)
        self.progress_label.config(
            text="第 %d / %d 个" % (self.index + 1, self.total))
        self.progress.set_ratio(self.index / float(self.total))
        self._set_buttons("quiz")

    @staticmethod
    def _fit_font(word):
        length = len(word)
        if length <= 10:
            size = 42
        elif length <= 14:
            size = 34
        elif length <= 20:
            size = 27
        else:
            size = 22
        return (FONT_EN, size, "bold")

    def reveal(self):
        if self.has_result or self.revealed or not self.queue:
            return
        word = self.queue[self.index]
        self.revealed = True
        self.meaning_label.config(text=word["meaning"], fg=TEXT, font=(FONT, 19))
        self.example_label.config(text=word["example"] or "")
        self._set_buttons("revealed")

    def rate(self, correct):
        if not self.revealed or self.locked or self.has_result:
            return
        if self.index >= len(self.queue):
            return

        self.locked = True
        word = self.queue[self.index]
        try:
            level, _due = self.db.record_review(word["id"], correct)
            tip = "%s · %s" % ("记住了" if correct else "没关系",
                               EbbinghausScheduler.describe(level))
        except ValueError:
            tip = "该单词已被删除，跳过"

        if correct:
            self.right_count += 1
        self.feedback_label.config(text=tip, fg=GREEN if correct else RED)
        self.progress.set_ratio((self.index + 1) / float(self.total))
        self.after(650, self._advance)

    def _advance(self):
        self.index += 1
        self.locked = False
        if self.index >= self.total:
            self._show_finished()
        else:
            self._show_card()

    def _show_finished(self):
        self.has_result = True
        self.progress.set_ratio(1.0)
        self.progress_label.config(text="本轮已完成")
        self.level_label.config(text="")
        self.word_label.config(text="今日任务完成", font=(FONT, 32, "bold"))
        self.phonetic_label.config(text=" ")
        accuracy = (self.right_count * 100.0 / self.total) if self.total else 0
        self.meaning_label.config(
            text="本轮复习 %d 个单词，答对 %d 个（%.0f%%）"
                 % (self.total, self.right_count, accuracy),
            fg=TEXT, font=(FONT, 18))
        self.example_label.config(text="记忆需要重复，明天再来巩固一次。")
        self.feedback_label.config(text="")
        self._set_buttons("finished")

    def _show_empty(self):
        self.has_result = True
        self.progress.set_ratio(0)
        self.progress_label.config(text="暂无任务")
        self.level_label.config(text="")
        self.word_label.config(text="今天没有待复习的单词", font=(FONT, 26, "bold"))
        self.phonetic_label.config(text=" ")

        if self.db.total_count() == 0:
            self.meaning_label.config(
                text="词库还是空的，先添加几个单词再开始吧。",
                fg=MUTED, font=(FONT, 15))
            self.done_btn.config(text="去添加单词",
                                 command=lambda: self.app.show_page("manage"))
        else:
            self.meaning_label.config(
                text="按记忆曲线，今天已经没有到期的单词了。",
                fg=MUTED, font=(FONT, 15))
            self.done_btn.config(text="查看学习统计",
                                 command=lambda: self.app.show_page("stats"))
        self.example_label.config(text="")
        self.feedback_label.config(text="")
        self._set_buttons("finished")

    def _set_buttons(self, state):
        if state == "quiz":
            self.reveal_btn.grid()
            self.reveal_btn.config(state="normal")
            self.known_btn.grid()
            self.unknown_btn.grid()
            self.known_btn.config(state="disabled")
            self.unknown_btn.config(state="disabled")
            self.done_btn.grid_remove()
        elif state == "revealed":
            self.reveal_btn.grid()
            self.reveal_btn.config(state="disabled")
            self.known_btn.grid()
            self.unknown_btn.grid()
            self.known_btn.config(state="normal")
            self.unknown_btn.config(state="normal")
            self.done_btn.grid_remove()
        else:  # finished
            self.reveal_btn.grid_remove()
            self.known_btn.grid_remove()
            self.unknown_btn.grid_remove()
            self.done_btn.grid()
