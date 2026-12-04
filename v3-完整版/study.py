"""今日学习页：三关制。

每一关独立判定、独立记绿点，全部通过才算这个词通关：

    第 1 关  看单词，自评「认识 / 不认识」
    第 2 关  看单词，从 4 个释义里选
    第 3 关  看释义，从 4 个单词里选

三关不连着考：过掉一关后该词排回队列（+5 位），下次出现时考下一关。
任何一关没过，同样排回队列，但**已过的关卡不会退回**（绿点保留）。

复习的老词：第 1 关点「认识」直接算通关；点「不认识」就转入完整三关流程。

新词入口按「通关数」达成目标：词不固定、词数固定。
队列快空时自动从词书补新词，直到今天通关的词数达到设置的目标。
"""

import random
import tkinter as tk

from charts import ThinProgress
from dpi import px
from scheduler import EbbinghausScheduler, GOOD, HARD, AGAIN
from theme import (BG, SURFACE, BORDER, TEXT, TEXT_2, TEXT_3, GREEN, RED,
                   AMBER, PRIMARY, PRIMARY_SOFT, GREEN_SOFT, RED_SOFT,
                   F_H1, F_SMALL, font, font_en)
from widgets import Button, Card, Centered, OptionButton, Pill, SpeakerButton

STAGE_SELF = 1        # 看词自评
STAGE_MEANING = 2     # 看词选义
STAGE_WORD = 3        # 看义选词
STAGE_DONE = 4        # 通关（不落库，仅内存标记）

RESHUFFLE_GAP = 5     # 没通过时往后排几个词
MAX_ATTEMPTS = 5      # 同一个词出现这么多次后可"暂时放下"
OPTION_COUNT = 4
STAGE_HINT = {
    STAGE_SELF: "第 1 关 · 看单词，自评",
    STAGE_MEANING: "第 2 关 · 看单词，选出释义",
    STAGE_WORD: "第 3 关 · 看释义，选出单词",
}


class StudyPage(tk.Frame):

    def __init__(self, parent, app, mode="review"):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self.mode = mode
        self.book_id = self.db.current_book_id()

        self.queue = []
        self.index = 0
        self.target = 0
        self.passed = 0          # 已通关的词数
        self.first_clear = 0     # 零失误通关的词数
        self.skipped = 0
        self.attempts = {}

        self.cur = None          # 当前词
        self.cur_stage = STAGE_SELF
        self.choice = None       # 自评结果 / 选中项下标
        self.options = []
        self.passed_this = None  # 本关是否通过
        self.state = "quiz"

        self._pool = []
        self._build()

    # ------------------------------------------------------------------ 构建

    def _build(self):
        holder = Centered(self, 920)
        holder.pack(fill="both", expand=True)
        wrap = tk.Frame(holder.inner, bg=BG)
        wrap.pack(fill="both", expand=True, padx=px(28), pady=px(22))

        # 顶部：返回 + 标题 + 状态
        header = tk.Frame(wrap, bg=BG)
        header.pack(fill="x")

        Button(header, "", lambda: self.app.show_page("home"), kind="ghost",
               icon="back", height=34, width=46).pack(side="left", anchor="n")

        titles = tk.Frame(header, bg=BG)
        titles.pack(side="left", padx=(px(10), 0), anchor="w")
        is_review = (self.mode == "review")
        tk.Label(titles, text="今日复习" if is_review else "学习新词",
                 bg=BG, fg=TEXT, font=F_H1).pack(anchor="w")
        tk.Label(titles,
                 text="看词直接判断，之后自动出答案" if is_review
                 else "每个词要过三关，全部通过才算学会",
                 bg=BG, fg=TEXT_3, font=F_SMALL).pack(anchor="w",
                                                      pady=(px(4), 0))
        self.status_pill = Pill(header, text="", fg=PRIMARY, bg=PRIMARY_SOFT)
        self.status_pill.pack(side="right", anchor="ne", pady=(px(4), 0))

        card = Card(wrap, radius=18, pad=24)
        card.pack(fill="both", expand=True, pady=(px(14), 0))
        body = card.body

        self.progress = ThinProgress(body, height=6)
        self.progress.pack(fill="x")

        meta = tk.Frame(body, bg=SURFACE)
        meta.pack(fill="x", pady=(px(12), 0))
        self.counter = tk.Label(meta, text="", bg=SURFACE, fg=TEXT_3,
                                font=F_SMALL)
        self.counter.pack(side="left")
        self.dots = StageDots3(meta)
        self.dots.pack(side="right")

        # 题面区
        self.face = tk.Frame(body, bg=SURFACE)
        self.face.pack(fill="both", expand=True)

        self.word_label = tk.Label(self.face, text="", bg=SURFACE, fg=TEXT,
                                   font=font_en(46, True))
        self.word_label.pack(pady=(px(18), 0))

        phon_row = tk.Frame(self.face, bg=SURFACE)
        phon_row.pack(pady=(px(6), 0))
        self.phonetic_label = tk.Label(phon_row, text="", bg=SURFACE,
                                       fg=TEXT_3, font=font_en(13))
        self.phonetic_label.pack(side="left")
        self.btn_speak = SpeakerButton(phon_row, self.speak_word)
        self.btn_speak.pack(side="left", padx=(px(6), 0))

        # 选项区（第 2、3 关用）
        self.options_frame = tk.Frame(self.face, bg=SURFACE)
        self.option_buttons = []

        # 答案区（挂在 face 里，这样能和题面按需调整先后顺序）
        self.answer = tk.Frame(self.face, bg=SURFACE)
        self.answer.columnconfigure(0, weight=1)

        self.stage_label = tk.Label(self.answer, text="", bg=SURFACE,
                                    fg=TEXT_3, font=F_SMALL)
        self.stage_label.grid(row=0, column=0, pady=(px(6), 0))

        self.meaning_label = tk.Label(self.answer, text="", bg=SURFACE,
                                      fg=TEXT, font=font(19),
                                      wraplength=px(700), justify="center")
        self.meaning_label.grid(row=1, column=0, pady=(px(8), 0))

        self.example_label = tk.Label(self.answer, text="", bg=SURFACE,
                                      fg=TEXT_2, font=font(13),
                                      wraplength=px(700), justify="center")
        self.example_label.grid(row=2, column=0, pady=(px(8), 0))

        # 底部按钮
        footer = tk.Frame(wrap, bg=BG)
        footer.pack(fill="x", pady=(px(14), 0))
        self.btn_bar = tk.Frame(footer, bg=BG)
        self.btn_bar.pack(expand=True)

        self.btn_unknown = Button(self.btn_bar, "不认识  2",
                                  lambda: self.judge(False), kind="soft_red",
                                  width=126, height=44)
        self.btn_known = Button(self.btn_bar, "认识  1",
                                lambda: self.judge(True), kind="soft_green",
                                width=126, height=44)
        self.btn_skip = Button(self.btn_bar, "暂时放下", self.skip,
                               kind="ghost", width=124, height=44)
        self.btn_wrong = Button(self.btn_bar, "记错了  3", self.flip_choice,
                                kind="ghost", width=124, height=44)
        self.btn_next = Button(self.btn_bar, "下一个", self.next_word,
                               kind="primary", width=132, height=44)
        self.btn_home = Button(self.btn_bar, "返回首页",
                               lambda: self.app.show_page("home"),
                               kind="primary", width=132, height=44)
        self.btn_again = Button(self.btn_bar, "再来一轮", self.start_session,
                                kind="ghost", width=132, height=44)
        self.btn_done = Button(self.btn_bar, "去词书看看",
                               lambda: self.app.show_page("books"),
                               kind="ghost", width=140, height=44)

        # 换行宽度跟着答案区走：用整页宽度算会大于卡片内宽，文字就不换行了
        self.answer.bind("<Configure>", self._on_answer_resize)

    def _on_answer_resize(self, event):
        width = max(px(240), event.width - px(36))
        for label in (self.meaning_label, self.example_label):
            label.config(wraplength=width)

    # ---------------------------------------------------------------- 会话

    def on_show(self):
        if not self.queue and self.state != "finished":
            self.start_session()
        elif self.state != "finished":
            self.status_pill.set_text(self._pill_text())
            self._refresh_pool()

    def start_session(self):
        self.book_id = self.db.current_book_id()
        self.index = 0
        self.passed = 0
        self.first_clear = 0
        self.skipped = 0
        self.attempts = {}
        self.state = "quiz"
        self._refresh_pool()

        if self.mode == "review":
            self.target = 0
            self.queue = self.db.review_queue(self.book_id)
        else:
            self.target = self.db.today_target()
            self.passed = self.db.new_done_today(self.book_id)
            self.queue = self.db.pending_new_words(self.book_id, limit=8)

        self.status_pill.set_text(self._pill_text())

        if not self.queue:
            self._show_empty()
        else:
            self._show_current()

    def _refresh_pool(self):
        self._pool = self.db.list_words(book_id=self.book_id)

    def _pill_text(self):
        if self.mode == "new":
            return "目标 %d 词 · 已通关 %d" % (self.target, self.passed)
        stats = self.db.today_stats(self.book_id)
        return "待复习 %d" % stats["due_review"]

    def _refill(self):
        """新词模式下队列快空了就补词，保证还有东西可做。"""
        if self.mode != "new":
            return
        if self.passed >= self.target:
            return
        if len(self.queue) > 3:
            return
        have = {w["id"] for w in self.queue}
        more = self.db.pending_new_words(self.book_id, limit=8,
                                         exclude=have)
        if more:
            self.queue.extend(more)

    # ---------------------------------------------------------------- 出题

    def _show_current(self):
        self._refill()
        if not self.queue:
            self._show_finished()
            return
        if self.index >= len(self.queue):
            self.index = 0

        word = self.queue[self.index]
        self.cur = word
        self.attempts[word["id"]] = self.attempts.get(word["id"], 0) + 1
        self.cur_stage = int(word.get("stage") or STAGE_SELF)
        if self.cur_stage >= STAGE_DONE:
            self.cur_stage = STAGE_SELF
        self.choice = None
        self.passed_this = None
        self.state = "quiz"

        self._render_face()
        self._update_meta()
        self._set_state("quiz")

    def _render_face(self):
        """按当前关卡摆题面。"""
        word = self.cur
        phon_row = self.phonetic_label.master

        for widget in (self.word_label, phon_row, self.options_frame,
                       self.answer):
            widget.pack_forget()
        for btn in self.option_buttons:
            btn.destroy()
        self.option_buttons = []
        self.options = []

        if self.cur_stage == STAGE_WORD:
            # 第 3 关：给释义，选单词
            self.answer.pack(fill="x", pady=(px(16), px(2)))
            self.stage_label.config(text="选出对应的单词")
            self.meaning_label.config(text=word["meaning"], fg=TEXT,
                                      font=font(26, True))
            self.example_label.config(text="")
            self._build_options(use_word=True)
            return

        self.word_label.config(text=word["word"],
                               font=self._fit_font(word["word"]))
        self.word_label.pack(pady=(px(12), 0))
        self.phonetic_label.config(text=word["phonetic"] or " ")
        phon_row.pack(pady=(px(6), 0))

        if self.cur_stage == STAGE_SELF:
            self.answer.pack(fill="x", pady=(px(16), 0))
            self.stage_label.config(text="先自己判断，答案马上揭晓")
            self.meaning_label.config(
                text="记得就点「认识」，不记得就点「不认识」",
                fg=TEXT_3, font=font(15))
            self.example_label.config(text="")
        else:
            self.answer.pack(fill="x", pady=(px(12), 0))
            self.stage_label.config(text="选出这个单词的释义")
            self.meaning_label.config(text="", fg=TEXT_3, font=font(15))
            self.example_label.config(text="")
            self._build_options(use_word=False)

    def _build_options(self, use_word):
        """从当前词书里抽 3 个其他词做干扰项。"""
        word = self.cur
        correct = word["word"] if use_word else word["meaning"]

        others = [w for w in self._pool if w["id"] != word["id"]]
        # 当前词书词太少时，从其它词书借干扰项，保证还是 4 选 1
        if len(others) < OPTION_COUNT - 1:
            have = {w["id"] for w in others} | {word["id"]}
            others += [w for w in self.db.list_words() if w["id"] not in have]
        random.shuffle(others)

        pool, seen = [], {correct}
        for item in others:
            text = item["word"] if use_word else item["meaning"]
            if text and text not in seen:
                seen.add(text)
                pool.append(text)
            if len(pool) >= OPTION_COUNT - 1:
                break

        options = [(correct, True)] + [(t, False) for t in pool]
        random.shuffle(options)
        self.options = options

        self.options_frame.pack(fill="x", pady=(px(10), 0))
        for i, (text, _ok) in enumerate(options):
            btn = OptionButton(self.options_frame, i, text,
                               lambda idx=i: self.choose(idx))
            btn.pack(fill="x", pady=(0, px(6)))
            self.option_buttons.append(btn)

    @staticmethod
    def _fit_font(text):
        length = len(text)
        if length <= 10:
            size = 46
        elif length <= 14:
            size = 37
        elif length <= 20:
            size = 29
        else:
            size = 23
        return font_en(size, True)

    def _update_meta(self):
        stage = self.cur_stage
        if self.mode == "new":
            self.counter.config(
                text="已通关 %d / %d · 队列剩余 %d"
                     % (self.passed, self.target, len(self.queue)))
            ratio = (self.passed / float(self.target)) if self.target else 0
        else:
            self.counter.config(text="剩余 %d 个" % len(self.queue))
            total = max(1, len(self.queue) + self.passed)
            ratio = self.passed / float(total)
        self.progress.set_ratio(min(1.0, ratio))
        self.dots.set_stage(stage - 1)

    # ---------------------------------------------------------------- 判定

    def judge(self, known):
        """第 1 关：自评。"""
        if self.state != "quiz" or self.cur_stage != STAGE_SELF:
            return
        self.choice = bool(known)

        learned = (self.cur["total_right"] + self.cur["total_wrong"]) > 0
        if known:
            # 复习词认识即通关；新词只是过了第一关
            self.passed_this = True
            self._next_stage = STAGE_DONE if learned else STAGE_MEANING
        else:
            self.passed_this = False
            # 复习词既然不认识，就转入完整三关，从第 2 关接着来
            self._next_stage = STAGE_MEANING if learned else STAGE_SELF

        self._enter_card()

    def choose(self, index):
        """第 2、3 关：选择题。"""
        if self.state != "quiz" or self.cur_stage not in (STAGE_MEANING,
                                                          STAGE_WORD):
            return
        if index >= len(self.options):
            return

        self.choice = index
        ok = self.options[index][1]
        self.passed_this = ok
        if ok:
            self._next_stage = STAGE_WORD if self.cur_stage == STAGE_MEANING \
                else STAGE_DONE
        else:
            self._next_stage = self.cur_stage

        for i, btn in enumerate(self.option_buttons):
            if self.options[i][1]:
                btn.mark("correct")
            elif i == index:
                btn.mark("wrong")
            btn.set_enabled(False)

        self._enter_card()

    # ---------------------------------------------------------------- 卡片

    def _enter_card(self):
        word = self.cur
        phon_row = self.phonetic_label.master

        # 卡片统一展示完整信息：单词 + 音标 + 释义 + 例句
        self.options_frame.pack_forget()
        self.word_label.pack_forget()
        phon_row.pack_forget()
        self.answer.pack_forget()

        self.word_label.config(text=word["word"], fg=TEXT,
                               font=self._fit_font(word["word"]))
        self.word_label.pack(pady=(px(16), 0))
        self.phonetic_label.config(text=word["phonetic"] or " ")
        phon_row.pack(pady=(px(6), 0))

        self.answer.pack(fill="x", pady=(px(14), 0))
        self.meaning_label.config(text=word["meaning"], fg=TEXT,
                                  font=font(19))
        self.example_label.config(text=word["example"] or "")

        if self.passed_this:
            self.stage_label.config(text="第 %d 关 通过" % self.cur_stage,
                                    fg=GREEN)
            # 通关点立刻亮起，让用户看到进度
            self.dots.set_stage(self.cur_stage)
        else:
            self.stage_label.config(
                text="第 %d 关 没通过 · 稍后再来一次" % self.cur_stage, fg=RED)
            self.dots.set_stage(self.cur_stage - 1)

        self.state = "card"
        self._set_state("card")

    def flip_choice(self):
        """看完答案发现判错了，反转本关结果。"""
        if self.state != "card":
            return
        self.passed_this = not self.passed_this
        if self.passed_this:
            if self.cur_stage == STAGE_SELF:
                learned = (self.cur["total_right"] +
                           self.cur["total_wrong"]) > 0
                self._next_stage = STAGE_DONE if learned else STAGE_MEANING
            elif self.cur_stage == STAGE_MEANING:
                self._next_stage = STAGE_WORD
            else:
                self._next_stage = STAGE_DONE
            self.stage_label.config(
                text="已改判：第 %d 关 通过" % self.cur_stage, fg=GREEN)
            self.dots.set_stage(self.cur_stage)
        else:
            self._next_stage = self.cur_stage
            self.stage_label.config(
                text="已改判：第 %d 关 没通过" % self.cur_stage, fg=RED)
            self.dots.set_stage(self.cur_stage - 1)

    def next_word(self):
        if self.state != "card" or not self.queue:
            return
        self.state = "loading"

        word = self.queue[self.index]
        wid = word["id"]

        if self.passed_this and self._next_stage == STAGE_DONE:
            self._finish_word(word)
        else:
            # next_stage 在判题时已经算好：通过则前进一关，
            # 失败则原地重来；复习词点「不认识」会特判为跳到第 2 关
            stage = self._next_stage
            fails = int(word.get("round_fails") or 0) + (0 if self.passed_this
                                                         else 1)
            try:
                self.db.set_stage(wid, stage, fails)
            except Exception:
                pass
            word["stage"] = stage
            word["round_fails"] = fails
            self._requeue()

        if self.state == "loading":
            self.after(90, self._advance)

    def _requeue(self):
        """把当前词挪到队列后第 5 位，下次换个词再考它。"""
        word = self.queue.pop(self.index)
        insert_at = min(self.index + RESHUFFLE_GAP, len(self.queue))
        self.queue.insert(insert_at, word)
        if self.index >= len(self.queue):
            self.index = 0

    def _finish_word(self, word):
        wid = word["id"]
        fails = int(word.get("round_fails") or 0)
        outcome = GOOD if fails == 0 else HARD
        try:
            level, _due = self.db.record_review_quality(wid, outcome)
            self.db.reset_stage(wid)
            tip = ("三关一次通过 · %s" % EbbinghausScheduler.describe(level)
                   if outcome == GOOD
                   else "过关了 · %s" % EbbinghausScheduler.describe(level))
        except ValueError:
            tip = "该单词已被删除"
        if fails == 0:
            self.first_clear += 1
        self.passed += 1
        self.queue.pop(self.index)
        if self.index >= len(self.queue):
            self.index = 0

        self.status_pill.set_text(self._pill_text())
        self._finish_tip = tip

        if self.mode == "new" and self.passed >= self.target:
            self._show_finished()
            return

    def skip(self):
        if self.state != "card" or not self.queue:
            return
        word = self.queue[self.index]
        if self.attempts.get(word["id"], 0) < MAX_ATTEMPTS:
            return
        self.state = "loading"
        try:
            self.db.record_review_quality(word["id"], AGAIN)
            self.db.reset_stage(word["id"])
        except ValueError:
            pass
        self.skipped += 1
        self.queue.pop(self.index)
        if self.index >= len(self.queue):
            self.index = 0
        self.after(90, self._advance)

    def _advance(self):
        self.state = "quiz"
        if self.mode == "new" and self.passed >= self.target:
            self._show_finished()
            return
        if not self.queue:
            self._show_finished()
        else:
            self._show_current()

    def speak_word(self):
        if not self.cur or self.state in ("finished", "loading"):
            return
        if not self.app.speaker.say(self.cur["word"]):
            self.stage_label.config(text="这台电脑没有可用的语音引擎",
                                    fg=AMBER)

    # ---------------------------------------------------------------- 页面态

    def _show_finished(self):
        self.state = "finished"
        self.progress.set_ratio(1.0)
        self.dots.set_stage(3)
        self.counter.config(text="本轮完成")
        self.stage_label.config(text="")
        self.word_label.config(text="今日任务完成", font=font(30, True))
        self.word_label.pack(pady=(px(12), 0))
        self.phonetic_label.master.pack_forget()
        self.options_frame.pack_forget()
        for btn in self.option_buttons:
            btn.destroy()
        self.option_buttons = []
        self.answer.pack(fill="x", pady=(px(10), 0))

        left = len(self.queue)
        if self.mode == "new":
            line = "今天通关 %d 个新词 · 三关一次通过 %d 个" % (
                self.passed, self.first_clear)
            if left:
                line += " · %d 个待明天继续" % left
        else:
            line = "复习完成 · 三关一次通过 %d 个" % self.first_clear
        if self.skipped:
            line += " · %d 个暂时放下" % self.skipped

        self.meaning_label.config(text=line, fg=TEXT, font=font(17))
        self.example_label.config(
            text="没通关的词已保留进度，明天从剩下的关卡接着来。")
        self._empty_mode = False
        self._set_state("finished")

    def _show_empty(self):
        self.state = "finished"
        self.progress.set_ratio(0)
        self.dots.set_stage(3)
        self.counter.config(text="暂无任务")
        self.stage_label.config(text="")
        self.word_label.config(text="今天没有要背的词", font=font(28, True))
        self.word_label.pack(pady=(px(12), 0))
        self.phonetic_label.master.pack_forget()
        self.options_frame.pack_forget()
        for btn in self.option_buttons:
            btn.destroy()
        self.option_buttons = []
        self.answer.pack(fill="x", pady=(px(10), 0))

        if self.db.total_count(self.book_id) == 0:
            tip = "这本词书还是空的，先去导入或添加单词。"
        elif self.mode == "new":
            tip = "今天的新词目标已经完成了，明天再来。"
        else:
            tip = "按记忆曲线，今天没有到期的单词了。"
        self.meaning_label.config(text=tip, fg=TEXT_3, font=font(15))
        self.example_label.config(text="")
        self._empty_mode = True
        self._set_state("finished")

    def _set_state(self, state):
        for child in self.btn_bar.winfo_children():
            child.pack_forget()

        if state == "quiz":
            if self.cur_stage == STAGE_SELF:
                self.btn_unknown.pack(side="left", padx=(0, px(10)))
                self.btn_known.pack(side="left")
            else:
                self.btn_skip.pack(side="left")
                self.btn_skip.pack_forget()      # 选择题用选项按钮，底部留空
        elif state == "card":
            if self.attempts.get(self.cur["id"], 0) >= MAX_ATTEMPTS:
                self.btn_skip.pack(side="left", padx=(0, px(10)))
            self.btn_wrong.pack(side="left", padx=(0, px(10)))
            self.btn_next.pack(side="left")
        elif getattr(self, "_empty_mode", False):
            self.btn_done.pack()
        else:
            self.btn_home.pack(side="left", padx=(0, px(10)))
            self.btn_again.pack(side="left")


class StageDots3(tk.Canvas):
    """三个通关点：过一关绿一个。"""

    def __init__(self, parent, size=12):
        self.size = px(size)
        self.gap = px(8)
        self.stage = 0
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0,
                         bd=0, width=(self.size * 3 + self.gap * 2),
                         height=self.size + px(4))
        self._draw()

    def set_stage(self, stage):
        self.stage = max(0, min(3, stage))
        self._draw()

    def _draw(self):
        self.delete("all")
        cy = (self.size + px(4)) / 2
        for i in range(3):
            cx = i * (self.size + self.gap) + self.size / 2
            fill = GREEN if i < self.stage else "#DCE3F1"
            self.create_oval(cx - self.size / 2, cy - self.size / 2,
                             cx + self.size / 2, cy + self.size / 2,
                             fill=fill, outline="")
