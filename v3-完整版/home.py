"""首页：全屏背景 + 毛玻璃卡片，学新词与复习两个入口。

布局全部按窗口实际尺寸计算，支持拉伸 / 最大化 / F11 全屏。
窗口尺寸变化时做 160ms 防抖，避免拖动过程中反复做高斯模糊。
"""

import tkinter as tk
from tkinter import font as tkfont

from dpi import px
from theme import TEXT, TEXT_2, BG, PRIMARY_SOFT, font, font_en
from widgets import round_rect

ACCENT = "#E9853C"
CARD_TITLE = "#243049"


class HomePage(tk.Frame):

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self.renderer = getattr(app, "renderer", None)

        self._size = (0, 0)
        self._pending = None

        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0,
                                bg="#1B2233")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_configure)
        self.after(30, self._fit)

    # ---------------------------------------------------------------- 尺寸

    def _on_configure(self, event):
        if event.widget is not self.canvas:
            return
        if event.width < 80 or event.height < 80:
            return
        if self._pending:
            self.after_cancel(self._pending)
        self._pending = self.after(160, self._fit)

    def _fit(self):
        self._pending = None
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 80 or h < 80:
            return
        if (w, h) == self._size:
            return
        self._size = (w, h)
        self._build(w, h)

    # ------------------------------------------------------------------ 构建

    def _build(self, W, H):
        c = self.canvas
        c.delete("all")

        if self.renderer:
            self.renderer.resize(W, H)
            c.create_image(0, 0, anchor="nw",
                           image=self.renderer.background_darkened(0.86))
        else:
            c.configure(bg="#2A3350")
            c.create_rectangle(0, 0, W, H, fill="#2A3350", outline="")

        self._draw_header(W, H)
        self._draw_titles(W, H)
        self._draw_cards(W, H)

    def _draw_header(self, W, H):
        c = self.canvas
        avatar = px(54)
        margin = px(44)

        if self.renderer:
            c.create_image(margin, px(38), anchor="nw",
                           image=self.renderer.circle_avatar(avatar))
        else:
            c.create_oval(margin, px(38), margin + avatar, px(38) + avatar,
                          fill="#FFFFFF", outline="")
            c.create_text(margin + avatar / 2, px(38) + avatar / 2, text="W",
                          fill="#4C6FFF", font=font_en(18, True))

        book = self.db.get_book(self.db.current_book_id())
        name = book["name"] if book else "未选择词书"
        f = tkfont.Font(font=font(11))
        tw = f.measure(name)
        pad = px(14)
        x2 = W - margin
        x1 = x2 - tw - pad * 2
        y1, y2 = px(50), px(82)
        round_rect(c, x1, y1, x2, y2, px(16), fill="#E9EDF6", outline="")
        c.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=name, fill="#233049",
                      font=font(11))

    def _draw_titles(self, W, H):
        c = self.canvas
        title_y = H * 0.26
        c.create_text(W / 2, title_y, text="单词记忆", fill="#FFFFFF",
                      font=font(36, True))
        c.create_text(W / 2, title_y + px(54), text="Ebbinghaus  艾宾浩斯记忆法",
                      fill="#E4E7F0", font=font_en(12))

    def _draw_cards(self, W, H):
        stats = self.db.today_stats(self.db.current_book_id())

        gap = px(34)
        card_w = min(px(440), max(px(280), (W * 0.66 - gap) / 2))
        card_h = min(card_w * 0.56, H * 0.34)
        total_w = card_w * 2 + gap
        x0 = (W - total_w) / 2
        y = min(H * 0.46, H - card_h - px(96))

        self._card(x0, y, card_w, card_h, "new", "学新词",
                   stats["new_available"])
        self._card(x0 + card_w + gap, y, card_w, card_h, "review", "复习",
                   stats["due_review"])

    def _card(self, x, y, w, h, key, title, value):
        c = self.canvas
        box = (x, y, x + w, y + h)
        tag = "card_" + key

        if self.renderer:
            image = self.renderer.glass(box, radius=px(22), blur=px(24),
                                        alpha=178)
            item = c.create_image(x, y, anchor="nw", image=image, tags=tag)
        else:
            round_rect(c, x, y, x + w, y + h, px(22), fill="#FFFFFF",
                       outline="", tags=tag)
            item = c.find_all()[-1]

        done = value <= 0
        c.create_text(x + px(26), y + px(26), text=title, anchor="nw",
                      fill=CARD_TITLE, font=font(15, True), tags=tag)
        c.create_text(x + px(24), y + h - px(24), text=str(value), anchor="sw",
                      fill=TEXT_2 if done else ACCENT,
                      font=font_en(46, True), tags=tag)
        if done:
            c.create_text(x + w - px(26), y + h - px(28), text="今日已完成",
                          anchor="se", fill="#6C7A93", font=font(10.5),
                          tags=tag)

        c.tag_bind(tag, "<Button-1>", lambda e, k=key: self._open(k))
        c.tag_bind(tag, "<Enter>", lambda e, k=key, b=box, i=item:
                   self._hover(k, b, i, True))
        c.tag_bind(tag, "<Leave>", lambda e, k=key, b=box, i=item:
                   self._hover(k, b, i, False))

    def _hover(self, key, box, item, entering):
        if not self.renderer:
            return
        self.canvas.configure(cursor="hand2" if entering else "")
        image = self.renderer.glass(box, radius=px(22), blur=px(24),
                                    alpha=214 if entering else 178)
        self.canvas.itemconfigure(item, image=image)

    def _open(self, key):
        self.app.show_page("study_review" if key == "review" else "study_new")

    # ------------------------------------------------------------------ 刷新

    def on_show(self):
        self._size = (0, 0)
        self._fit()
