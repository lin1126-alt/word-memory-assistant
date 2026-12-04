"""今日学习页。

交互流程（不再有“显示答案”这一步）：
    看词 → 直接点“认识 / 不认识” → 立即揭示答案 → 手动点“下一个”
    · 揭示后若发现判错了，点“选错了”可以改判
    · 判为“不认识”的词重排到队列后第 3 位，直到答“认识”为止
    · 同一个词本轮出现 5 次仍未通过，给出“暂时放下”的逃生通道
"""

import tkinter as tk

from charts import StageDots, ThinProgress
from dpi import px
from scheduler import EbbinghausScheduler, GOOD, HARD, AGAIN
from theme import (BG, SURFACE, BORDER, TEXT, TEXT_3, GREEN, RED, AMBER,
                   PRIMARY, PRIMARY_SOFT, F_H1, F_SMALL, font, font_en)
from widgets import Button, Card, Pill

# 重排时向后隔几个词
RESHUFFLE_GAP = 3
# 同一个词最多出现几次后给出“暂时放下”
MAX_ATTEMPTS = 5


class StudyPage(tk.Frame):

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db

        self.queue = []
        self.index = 0
        self.total = 0
        self.passed = 0
        self.first_right = 0
        self.skipped = 0
        self.attempts = {}      # wid -> 本轮出现次数
        self.wrongs = {}        # wid -> 本轮判为“不认识”的次数
        self.choice = None      # 当前词的判断：True 认识 / False 不认识
        self.state = "quiz"     # quiz / revealed / finished
        self._build()

    # ------------------------------------------------------------------ 构建

    def _build(self):
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True, padx=px(28), pady=px(22))

        header = tk.Frame(wrap, bg=BG)
        header.pack(fill="x")
        titles = tk.Frame(header, bg=BG)
        titles.pack(side="left", anchor="w")
        tk.Label(titles, text="今日学习", bg=BG, fg=TEXT,
                 font=F_H1).pack(anchor="w")
        tk.Label(titles, text="先判断自己是否记得，答案随后揭晓",
                 bg=BG, fg=TEXT_3, font=F_SMALL).pack(anchor="w",
                                                      pady=(px(4), 0))
        self.status_pill = Pill(header, text="", fg=PRIMARY, bg=PRIMARY_SOFT)
        self.status_pill.pack(side="right", anchor="e", pady=(px(8), 0))

        card = Card(wrap, radius=18, pad=24)
        card.pack(fill="both", expand=True, pady=(px(16), 0))
        body = card.body

        self.progress = ThinProgress(body, height=6)
        self.progress.pack(fill="x")

        meta = tk.Frame(body, bg=SURFACE)
        meta.pack(fill="x", pady=(px(12), 0))
        self.counter = tk.Label(meta, text="", bg=SURFACE, fg=TEXT_3,
                                font=F_SMALL)
        self.counter.pack(side="left")
        self.stage = StageDots(meta)
        self.stage.pack(side="right")

        center = tk.Frame(body, bg=SURFACE)
        center.pack(fill="both", expand=True)
        center.columnconfigure(0, weight=1)
        center.rowconfigure(0, weight=1)
        center.rowconfigure(3, weight=1)

        self.word_label = tk.Label(center, text="", bg=SURFACE, fg=TEXT,
                                   font=font_en(46, True))
        self.word_label.grid(row=1, column=0)

        self.phonetic_label = tk.Label(center, text="", bg=SURFACE, fg=TEXT_3,
                                       font=font_en(13))
        self.phonetic_label.grid(row=2, column=0, pady=(px(8), 0))

        tk.Frame(body, bg=BORDER, height=1).pack(fill="x")

        answer = tk.Frame(body, bg=SURFACE)
        answer.pack(fill="both", expand=True)
        answer.columnconfigure(0, weight=1)
        answer.rowconfigure(0, weight=1)
        answer.rowconfigure(5, weight=1)

        self.choice_label = tk.Label(answer, text="", bg=SURFACE, fg=TEXT_3,
                                     font=F_SMALL)
        self.choice_label.grid(row=1, column=0, pady=(px(4), 0))

        self.meaning_label = tk.Label(answer, text="", bg=SURFACE, fg=TEXT,
                                      font=font(19), wraplength=px(580),
                                      justify="center")
        self.meaning_label.grid(row=2, column=0, pady=(px(10), 0))

        self.example_label = tk.Label(answer, text="", bg=SURFACE, fg=TEXT_3,
                                      font=F_SMALL, wraplength=px(580),
                                      justify="center")
        self.example_label.grid(row=3, column=0, pady=(px(10), 0))

        self.feedback_label = tk.Label(answer, text="", bg=SURFACE,
                                       fg=TEXT_3, font=F_SMALL)
        self.feedback_label.grid(row=4, column=0, pady=(px(8), 0))

        footer = tk.Frame(wrap, bg=BG)
        footer.pack(fill="x", pady=(px(16), 0))
        # 按钮成组居中，减少鼠标移动距离
        self.btn_bar = tk.Frame(footer, bg=BG)
        self.btn_bar.pack(expand=True)

        self.btn_unknown = Button(self.btn_bar, "不认识  2",
                                  lambda: self.judge(False), kind="soft_red",
                                  width=124, height=44)
        self.btn_known = Button(self.btn_bar, "认识  1",
                                lambda: self.judge(True), kind="soft_green",
                                width=124, height=44)
        self.btn_skip = Button(self.btn_bar, "暂时放下", self.skip,
                               kind="ghost", width=124, height=44)
        self.btn_wrong = Button(self.btn_bar, "选错了  3", self.flip_choice,
                                kind="ghost", width=124, height=44)
        self.btn_next = Button(self.btn_bar, "下一个", self.next_word,
                               kind="primary", width=132, height=44)
        self.btn_done = Button(self.btn_bar, "查看学习统计",
                               lambda: self.app.show_page("stats"),
                               kind="ghost", width=160, height=44)

        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, event):
        width = max(px(300), event.width - px(150))
        for label in (self.meaning_label, self.example_label):
            label.config(wraplength=width)

    # ---------------------------------------------------------------- 会话

    def on_show(self):
        if not self.queue and self.state != "finished":
            self.start_session()
        elif self.state != "finished":
            self.status_pill.set_text(self._pill_text())

    def start_session(self):
        self.queue = self.db.review_queue()
        self.index = 0
        self.total = len(self.queue)
        self.passed = 0
        self.first_right = 0
        self.skipped = 0
        self.attempts = {}
        self.wrongs = {}
        self.choice = None
        self.state = "quiz"
        self.status_pill.set_text(self._pill_text())

        if not self.queue:
            self._show_empty()
        else:
            self._show_card()

    def _pill_text(self):
        stats = self.db.today_stats()
        return "待复习 %d · 新词 %d" % (stats["due_review"],
                                        stats["new_available"])

    def _show_card(self):
        word = self.queue[self.index]
        wid = word["id"]
        self.attempts[wid] = self.attempts.get(wid, 0) + 1
        self.wrongs.setdefault(wid, 0)
        self.choice = None
        self.state = "quiz"

        self.word_label.config(text=word["word"],
                               font=self._fit_font(word["word"]), fg=TEXT)
        self.phonetic_label.config(text=word["phonetic"] or " ")
        self.choice_label.config(text="")
        self.meaning_label.config(text="记得就点“认识”，不记得就点“不认识”",
                                  fg=TEXT_3, font=font(15))
        self.example_label.config(text="")
        self.feedback_label.config(text="")

        level = word["level"]
        self.stage.set_level(level if (word["total_right"] +
                                       word["total_wrong"]) else 0)
        self.counter.config(
            text="已掌握 %d / %d · 本轮剩余 %d"
                 % (self.passed, self.total, len(self.queue)))
        self.progress.set_ratio(self.passed / float(self.total or 1))
        self._set_state("quiz")

    @staticmethod
    def _fit_font(word):
        length = len(word)
        if length <= 10:
            size = 46
        elif length <= 14:
            size = 37
        elif length <= 20:
            size = 29
        else:
            size = 23
        return font_en(size, True)

    # ---------------------------------------------------------------- 判题

    def judge(self, choice):
        """第一步：直接判断，不必先看答案。"""
        if self.state != "quiz" or not self.queue:
            return
        self.choice = bool(choice)
        self._reveal()

    def _reveal(self):
        word = self.queue[self.index]
        self.meaning_label.config(text=word["meaning"], fg=TEXT,
                                  font=font(19))
        self.example_label.config(text=word["example"] or "")

        if self.choice:
            self.choice_label.config(text="你的判断：认识", fg=GREEN)
        else:
            self.choice_label.config(text="你的判断：不认识", fg=RED)

        self.feedback_label.config(text="")
        self.state = "revealed"
        self._set_state("revealed")

    def flip_choice(self):
        """第二步：看完答案发现判错了，可以改判。"""
        if self.state != "revealed":
            return
        self.choice = not self.choice
        if self.choice:
            self.choice_label.config(text="已改判为：认识", fg=GREEN)
        else:
            self.choice_label.config(text="已改判为：不认识", fg=RED)

    def next_word(self):
        """第三步：进入下一个。只有这里才真正写数据库。"""
        if self.state != "revealed" or not self.queue:
            return
        self.state = "loading"      # 防止延时切换期间连点

        word = self.queue[self.index]
        wid = word["id"]

        if self.choice:
            # 通过：一次答对记 good，错过后再答对记 hard
            outcome = GOOD if self.wrongs.get(wid, 0) == 0 else HARD
            try:
                level, _due = self.db.record_review_quality(wid, outcome)
                tip = ("一次答对 · %s" % EbbinghausScheduler.describe(level)
                       if outcome == GOOD
                       else "这次记住了 · %s" % EbbinghausScheduler.describe(level))
            except ValueError:
                tip = "该单词已被删除，跳过"

            self.feedback_label.config(
                text=tip, fg=GREEN if outcome == GOOD else AMBER)
            if self.wrongs.get(wid, 0) == 0:
                self.first_right += 1
            self.passed += 1
            self.queue.pop(self.index)
        else:
            # 不认识：不写库，直接重排
            self.wrongs[wid] = self.wrongs.get(wid, 0) + 1
            moved = self.queue.pop(self.index)
            insert_at = min(self.index + RESHUFFLE_GAP, len(self.queue))
            self.queue.insert(insert_at, moved)

        if self.index >= len(self.queue):
            self.index = 0

        if not self.queue:
            self._show_finished()
        else:
            self.after(120, self._show_card)

    def skip(self):
        """逃生通道：同一个词反复记不住时先放下，明天再来。"""
        if self.state != "revealed" or not self.queue:
            return
        word = self.queue[self.index]
        wid = word["id"]
        if self.attempts.get(wid, 0) < MAX_ATTEMPTS:
            return
        self.state = "loading"

        try:
            self.db.record_review_quality(wid, AGAIN)
        except ValueError:
            pass
        self.skipped += 1
        self.queue.pop(self.index)
        if self.index >= len(self.queue):
            self.index = 0

        if not self.queue:
            self._show_finished()
        else:
            self.after(120, self._show_card)

    # ---------------------------------------------------------------- 页面态

    def _show_finished(self):
        self.state = "finished"
        self.progress.set_ratio(1.0)
        self.stage.set_level(7)
        self.counter.config(text="本轮已完成")
        self.choice_label.config(text="")
        self.word_label.config(text="今日任务完成", font=font(30, True))
        self.phonetic_label.config(text=" ")

        rate = (self.first_right * 100.0 / self.total) if self.total else 0
        # 这里报“一次通过”口径，与统计页的“最终正确率”区分开，避免两个数字打架
        line = ("本轮 %d 个词全部通过 · 一次答对 %d 个（%.0f%%）"
                % (self.total, self.first_right, rate))
        if self.skipped:
            line += " · %d 个暂时放下" % self.skipped
        self.meaning_label.config(text=line, fg=TEXT, font=font(18))
        self.example_label.config(text="不熟的词已按新间隔安排，明天再来巩固。")
        self.feedback_label.config(text="")
        self.btn_done.set_text("查看学习统计")
        self.btn_done.command = lambda: self.app.show_page("stats")
        self._set_state("finished")

    def _show_empty(self):
        self.state = "finished"
        self.progress.set_ratio(0)
        self.stage.set_level(0)
        self.counter.config(text="暂无任务")
        self.choice_label.config(text="")
        self.word_label.config(text="今天没有待复习的单词", font=font(26, True))
        self.phonetic_label.config(text=" ")

        if self.db.total_count() == 0:
            self.meaning_label.config(text="词库还是空的，先添加几个单词再开始吧。",
                                      fg=TEXT_3, font=font(15))
            self.btn_done.set_text("去添加单词")
            self.btn_done.command = lambda: self.app.show_page("manage")
        else:
            self.meaning_label.config(text="按记忆曲线，今天已经没有到期的单词了。",
                                      fg=TEXT_3, font=font(15))
            self.btn_done.set_text("查看学习统计")
            self.btn_done.command = lambda: self.app.show_page("stats")
        self.example_label.config(text="")
        self.feedback_label.config(text="")
        self._set_state("finished")

    def _set_state(self, state):
        for child in self.btn_bar.winfo_children():
            child.pack_forget()

        if state == "quiz":
            self.btn_unknown.pack(side="left", padx=(0, px(10)))
            self.btn_known.pack(side="left")
        elif state == "revealed":
            word = self.queue[self.index]
            if self.attempts.get(word["id"], 0) >= MAX_ATTEMPTS:
                self.btn_skip.pack(side="left", padx=(0, px(10)))
            self.btn_wrong.pack(side="left", padx=(0, px(10)))
            self.btn_next.pack(side="left")
        else:
            self.btn_done.pack()
