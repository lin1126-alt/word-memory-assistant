"""v2 自绘组件：圆角卡片、圆角按钮、侧栏导航项、图标、编辑对话框。

tkinter 原生控件做不出圆角和投影，这里的做法是把所有视觉元素画在 Canvas 上，
再把内容 Frame 嵌进 Canvas —— 只要内嵌区域完全落在圆角以内，圆角就不会被方形内容破坏。
"""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox

from theme import (BG, SURFACE, SURFACE_ALT, BORDER, SHADOW, PRIMARY,
                   PRIMARY_HOVER, PRIMARY_PRESS, PRIMARY_SOFT, NAV_ACTIVE,
                   NAV_TEXT, NAV_TEXT_ACTIVE, TEXT, TEXT_2, TEXT_3,
                   GREEN, GREEN_SOFT, RED, RED_SOFT, F_BODY, F_SMALL, F_BTN,
                   font, font_en)
from dpi import px


# ---------------------------------------------------------------- 绘图基元

def round_rect(canvas, x1, y1, x2, y2, r, **kwargs):
    """圆角矩形（用平滑多边形近似，适合任何半径）。"""
    if x2 - x1 < 2:
        x2 = x1 + 2
    if y2 - y1 < 2:
        y2 = y1 + 2
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


def draw_icon(canvas, kind, cx, cy, size, color, tags=()):
    """在 Canvas 上画一个线性几何图标。"""
    s = size / 2.0
    w = max(1, px(1.6))
    common = {"fill": color, "width": w, "capstyle": "round",
              "joinstyle": "round", "tags": tags}

    if kind == "book":
        canvas.create_rectangle(cx - s, cy - s * 0.85, cx + s, cy + s * 0.85,
                                outline=color, width=w, tags=tags)
        canvas.create_line(cx, cy - s * 0.85, cx, cy + s * 0.85, **common)
        canvas.create_line(cx - s * 0.7, cy - s * 0.35, cx - s * 0.25,
                           cy - s * 0.35, **common)
        canvas.create_line(cx + s * 0.25, cy - s * 0.35, cx + s * 0.7,
                           cy - s * 0.35, **common)
    elif kind == "list":
        for i, dy in enumerate((-0.55, 0.0, 0.55)):
            canvas.create_oval(cx - s, cy + dy * s - px(2), cx - s + px(4),
                               cy + dy * s + px(2), fill=color, outline="",
                               tags=tags)
            canvas.create_line(cx - s + px(8), cy + dy * s, cx + s,
                               cy + dy * s, **common)
    elif kind == "chart":
        canvas.create_line(cx - s, cy + s * 0.9, cx + s, cy + s * 0.9, **common)
        for i, (dx, h) in enumerate(((-0.5, 0.9), (0.0, 1.5), (0.5, 0.65))):
            canvas.create_line(cx + dx * s, cy + s * 0.9,
                               cx + dx * s, cy + s * 0.9 - s * h,
                               **common)
    elif kind == "plus":
        canvas.create_line(cx - s * 0.7, cy, cx + s * 0.7, cy, **common)
        canvas.create_line(cx, cy - s * 0.7, cx, cy + s * 0.7, **common)
    elif kind == "trash":
        canvas.create_line(cx - s * 0.75, cy - s * 0.45, cx + s * 0.75,
                           cy - s * 0.45, **common)
        canvas.create_line(cx - s * 0.3, cy - s * 0.45, cx - s * 0.22,
                           cy - s * 0.8, cx + s * 0.22, cy - s * 0.8,
                           cx + s * 0.3, cy - s * 0.45, **common)
        canvas.create_line(cx - s * 0.5, cy - s * 0.2, cx - s * 0.42,
                           cy + s * 0.8, cx + s * 0.42, cy + s * 0.8,
                           cx + s * 0.5, cy - s * 0.2, **common)
    elif kind == "import":
        canvas.create_line(cx, cy - s * 0.9, cx, cy + s * 0.3, **common)
        canvas.create_line(cx - s * 0.45, cy - s * 0.05, cx, cy + s * 0.4,
                           cx + s * 0.45, cy - s * 0.05, **common)
        canvas.create_line(cx - s * 0.8, cy + s * 0.85, cx + s * 0.8,
                           cy + s * 0.85, **common)


# ---------------------------------------------------------------- 标签胶囊

class Pill(tk.Canvas):
    """圆角小标签，用于显示状态摘要。"""

    def __init__(self, parent, text="", fg=PRIMARY, bg=PRIMARY_SOFT,
                 height=26, font_spec=None, **kwargs):
        self._font = font_spec or F_SMALL
        self._fg = fg
        self._bg = bg
        self._text = text
        self.ch = px(height)
        w = self._measure(text) + px(24)
        self.cw = w
        super().__init__(parent, width=w, height=self.ch,
                         bg=parent.cget("bg"), highlightthickness=0, bd=0,
                         **kwargs)
        self._draw()

    def _measure(self, text):
        return tkfont.Font(font=self._font).measure(text)

    def _draw(self):
        self.delete("all")
        round_rect(self, 0, 0, self.cw, self.ch, self.ch / 2, fill=self._bg,
                   outline="")
        self.create_text(self.cw / 2, self.ch / 2, text=self._text,
                         fill=self._fg, font=self._font)

    def set_text(self, text, fg=None, bg=None):
        if fg:
            self._fg = fg
        if bg:
            self._bg = bg
        self._text = text
        self.cw = self._measure(text) + px(24)
        self.configure(width=self.cw)
        self._draw()


# ------------------------------------------------------------------ 卡片

class Card(tk.Frame):
    """圆角卡片。

    pad 默认等于圆角半径，保证内嵌内容不会盖住圆角。
    """

    def __init__(self, parent, radius=16, pad=None, bg=SURFACE,
                 shadow=True, height=None, page_bg=None, **kwargs):
        page_bg = page_bg or parent.cget("bg")
        super().__init__(parent, bg=page_bg, **kwargs)
        self.radius = px(radius)
        self.pad = self.radius if pad is None else px(pad)
        self.card_bg = bg
        self.shadow = shadow
        self.page_bg = page_bg

        kw = {"height": px(height)} if height else {}
        # width=1 很关键：Canvas 默认请求 10cm 宽，会把卡片撑得很宽
        self.canvas = tk.Canvas(self, bg=page_bg, highlightthickness=0,
                                bd=0, width=1, **kw)
        self.canvas.pack(fill="both", expand=True)

        self.body = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window(0, 0, anchor="nw",
                                              window=self.body)
        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, event):
        w, h = event.width, event.height
        self.canvas.delete("cardbg")
        r = self.radius
        lift = px(3) if self.shadow else 0

        if self.shadow:
            round_rect(self.canvas, px(2), px(4), w - px(2), h - px(1), r,
                       fill=SHADOW, outline="", tags="cardbg")

        round_rect(self.canvas, 0, 0, w, h - lift, r,
                   fill=self.card_bg, outline=BORDER, tags="cardbg")
        self.canvas.coords(self._win, self.pad, self.pad)
        self.canvas.itemconfig(
            self._win,
            width=max(1, w - self.pad * 2),
            height=max(1, h - lift - self.pad * 2))
        self.canvas.tag_lower("cardbg")


# ------------------------------------------------------------------ 按钮

class Button(tk.Canvas):
    """圆角按钮，支持 hover / 按下 / 禁用三种状态。"""

    PALETTE = {
        "primary": (PRIMARY, PRIMARY_HOVER, PRIMARY_PRESS, "#FFFFFF", None),
        "ghost": (SURFACE, SURFACE_ALT, "#EEF2FA", TEXT, BORDER),
        "soft_green": (GREEN_SOFT, "#D9F2E5", "#CAEBDC", GREEN, None),
        "soft_red": (RED_SOFT, "#FBE0E0", "#F7D2D2", RED, None),
        "navy": ("#1B2436", "#232E44", "#111827", "#FFFFFF", None),
    }

    def __init__(self, parent, text, command=None, kind="primary",
                 width=None, icon=None, height=40, font_spec=None,
                 **kwargs):
        self.kind = kind
        self.command = command
        self.icon = icon
        self.enabled = True
        self._hover = False
        self._press = False

        self._font = font_spec or F_BTN
        f = tkfont.Font(font=self._font)
        text_w = f.measure(text) if text else 0
        icon_w = px(20) if icon else 0
        gap = px(6) if (icon and text) else 0
        pad_x = px(22)
        w = px(width) if width else text_w + icon_w + gap + pad_x * 2
        h = px(height)

        super().__init__(parent, width=w, height=h,
                         bg=parent.cget("bg"), highlightthickness=0, bd=0,
                         **kwargs)
        self.cw, self.ch = w, h
        self._text = text

        self._draw()
        for seq, handler in (("<Enter>", self._on_enter),
                             ("<Leave>", self._on_leave),
                             ("<ButtonPress-1>", self._on_press),
                             ("<ButtonRelease-1>", self._on_release)):
            self.bind(seq, handler)

    # -- 状态 ---------------------------------------------------------

    def _colors(self):
        fill, hover, press, fg, border = self.PALETTE.get(
            self.kind, self.PALETTE["ghost"])
        if not self.enabled:
            return ("#F1F4F9", "#F1F4F9", "#F1F4F9", TEXT_3, BORDER)
        if self._press:
            return (press, press, press, fg, border)
        if self._hover:
            return (hover, hover, hover, fg, border)
        return (fill, hover, press, fg, border)

    def _draw(self):
        self.delete("all")
        fill, _hover, _press, fg, border = self._colors()
        r = px(9)
        round_rect(self, 0, 0, self.cw, self.ch, r, fill=fill,
                   outline=border or "", width=px(1))

        cx = self.cw / 2
        if self.icon:
            text_w = tkfont.Font(font=self._font).measure(self._text or "")
            total = px(20) + (px(6) + text_w if self._text else 0)
            start = cx - total / 2
            draw_icon(self, self.icon, start + px(10), self.ch / 2,
                      px(16), fg)
            if self._text:
                self.create_text(start + px(20) + px(6), self.ch / 2,
                                 text=self._text, anchor="w", fill=fg,
                                 font=self._font)
        elif self._text:
            self.create_text(cx, self.ch / 2, text=self._text, fill=fg,
                             font=self._font)

    # -- 交互 ---------------------------------------------------------

    def _on_enter(self, _e):
        if self.enabled:
            self._hover = True
            self.configure(cursor="hand2")
            self._draw()

    def _on_leave(self, _e):
        self._hover = False
        self._press = False
        self._draw()

    def _on_press(self, _e):
        if self.enabled:
            self._press = True
            self._draw()

    def _on_release(self, _e):
        was_press = self._press
        self._press = False
        self._draw()
        if was_press and self.enabled and self.command:
            self.command()

    def set_enabled(self, flag):
        self.enabled = bool(flag)
        self.configure(cursor="hand2" if flag else "")
        self._draw()

    def set_text(self, text):
        self._text = text
        self._draw()

    def enable(self):
        self.set_enabled(True)

    def disable(self):
        self.set_enabled(False)


# ---------------------------------------------------------------- 导航项

class NavItem(tk.Canvas):
    """侧栏导航项：选中时显示圆角底色 + 左侧高亮条。"""

    def __init__(self, parent, text, icon, command, width, height=52):
        super().__init__(parent, width=px(width), height=px(height),
                         bg=parent.cget("bg"), highlightthickness=0, bd=0)
        self.text = text
        self.icon = icon
        self.command = command
        self.active = False
        self._hover = False
        self.cw, self.ch = px(width), px(height)
        self._draw()
        self.bind("<Button-1>", lambda e: self.command())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, _e):
        self._hover = True
        self.configure(cursor="hand2")
        self._draw()

    def _on_leave(self, _e):
        self._hover = False
        self._draw()

    def set_active(self, flag):
        self.active = flag
        self._draw()

    def _draw(self):
        self.delete("all")
        r = px(10)
        if self.active:
            round_rect(self, 0, 0, self.cw, self.ch, r, fill=NAV_ACTIVE,
                       outline="")
            round_rect(self, 0, self.ch * 0.22, px(3), self.ch * 0.78,
                       px(2), fill=PRIMARY, outline="")
            color = NAV_TEXT_ACTIVE
        elif self._hover:
            round_rect(self, 0, 0, self.cw, self.ch, r, fill="#1A2333",
                       outline="")
            color = "#C9D4E6"
        else:
            color = NAV_TEXT

        icon_x = px(18)
        draw_icon(self, self.icon, icon_x, self.ch / 2, px(17), color)
        self.create_text(icon_x + px(20), self.ch / 2, text=self.text,
                         anchor="w", fill=color,
                         font=font(13, bold=self.active))


# ------------------------------------------------------------------ 输入框

class Input(tk.Frame):
    """带圆角边框的输入框（外壳自绘，内部是原生 Entry）。"""

    def __init__(self, parent, placeholder="", width=220, **kwargs):
        parent_bg = parent.cget("bg")
        super().__init__(parent, bg=parent_bg)
        self.canvas = tk.Canvas(self, height=px(38), width=px(width),
                                bg=parent_bg, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        self.entry = tk.Entry(self.canvas, bd=0, relief="flat",
                              bg=SURFACE, fg=TEXT, font=F_BODY,
                              insertbackground=TEXT, highlightthickness=0)
        self._win = self.canvas.create_window(px(14), px(19), anchor="w",
                                              window=self.entry,
                                              width=px(width) - px(28))
        self.placeholder = placeholder
        self._showing = False
        self._focus = False

        self.canvas.bind("<Configure>", self._redraw)
        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)

        if placeholder:
            self._show_placeholder()

    def _redraw(self, event=None):
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        self.canvas.delete("frame")
        border = PRIMARY if self._focus else BORDER
        round_rect(self.canvas, 0, 0, w, h, px(9), fill=SURFACE,
                   outline=border, width=px(1.4 if self._focus else 1),
                   tags="frame")
        self.canvas.tag_lower("frame")
        self.canvas.coords(self._win, px(14), h / 2)

    def _show_placeholder(self):
        self._showing = True
        self.entry.insert(0, self.placeholder)
        self.entry.config(fg=TEXT_3)

    def _on_focus_in(self, _e=None):
        self._focus = True
        if self._showing:
            self.entry.delete(0, "end")
            self.entry.config(fg=TEXT)
            self._showing = False
        self._redraw()

    def _on_focus_out(self, _e=None):
        self._focus = False
        if not self.entry.get().strip():
            self._show_placeholder()
        self._redraw()

    def value(self):
        return "" if self._showing else self.entry.get().strip()

    def bind_key(self, seq, handler):
        self.entry.bind(seq, handler)


# ---------------------------------------------------------------- 对话框

class WordDialog(tk.Toplevel):
    """新增 / 编辑单词。"""

    def __init__(self, parent, db, word=None, on_saved=None):
        super().__init__(parent)
        self.db = db
        self.word = word
        self.on_saved = on_saved

        self.title("编辑单词" if word else "新增单词")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())

        self._build()
        self._center(parent.winfo_toplevel())
        self.grab_set()
        self.entry_word.focus_set()

    def _field(self, parent, label, row):
        tk.Label(parent, text=label, bg=SURFACE, fg=TEXT_2,
                 font=F_SMALL).grid(row=row * 2, column=0, sticky="w",
                                    pady=(px(12), px(5)))
        entry = tk.Entry(parent, width=34, font=F_BODY, bg=SURFACE_ALT,
                         fg=TEXT, relief="flat", highlightthickness=px(1),
                         highlightbackground=BORDER, highlightcolor=PRIMARY,
                         insertbackground=TEXT)
        entry.grid(row=row * 2 + 1, column=0, columnspan=2, sticky="we",
                   ipady=px(6), ipadx=px(6))
        return entry

    def _build(self):
        card = Card(self, radius=18, pad=20, height=430, shadow=False)
        card.pack(fill="both", expand=True, padx=px(10), pady=px(10))
        body = card.body

        form = tk.Frame(body, bg=SURFACE)
        form.pack(fill="both", expand=True)
        form.columnconfigure(0, weight=1)

        self.entry_word = self._field(form, "单词", 0)
        self.entry_phonetic = self._field(form, "音标", 1)
        self.entry_meaning = self._field(form, "释义", 2)

        tk.Label(form, text="例句", bg=SURFACE, fg=TEXT_2,
                 font=F_SMALL).grid(row=6, column=0, sticky="w",
                                    pady=(px(12), px(5)))
        self.text_example = tk.Text(form, height=3, width=34, font=F_BODY,
                                    bg=SURFACE_ALT, fg=TEXT, relief="flat",
                                    highlightthickness=px(1),
                                    highlightbackground=BORDER,
                                    highlightcolor=PRIMARY, wrap="word",
                                    padx=px(8), pady=px(6))
        self.text_example.grid(row=7, column=0, sticky="we")

        if self.word:
            self.entry_word.insert(0, self.word["word"])
            self.entry_phonetic.insert(0, self.word["phonetic"])
            self.entry_meaning.insert(0, self.word["meaning"])
            self.text_example.insert("1.0", self.word["example"])

        footer = tk.Frame(body, bg=SURFACE)
        footer.pack(fill="x", pady=(px(18), 0))
        Button(footer, "取消", self.destroy, kind="ghost",
               height=38).pack(side="right")
        Button(footer, "保存", self._save, kind="primary",
               height=38).pack(side="right", padx=(0, px(10)))

        self.bind("<Return>", lambda e: self._save())
        self.bind("<Escape>", lambda e: self.destroy())

    def _center(self, parent):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - h) // 3
        self.geometry("+%d+%d" % (max(0, x), max(0, y)))

    def _save(self):
        word = self.entry_word.get().strip()
        phonetic = self.entry_phonetic.get().strip()
        meaning = self.entry_meaning.get().strip()
        example = self.text_example.get("1.0", "end").strip()

        try:
            if self.word:
                self.db.update_word(self.word["id"], word=word,
                                    phonetic=phonetic, meaning=meaning,
                                    example=example)
            else:
                self.db.add_word(word, meaning, phonetic, example)
        except ValueError as exc:
            messagebox.showwarning("无法保存", str(exc), parent=self)
            return

        self.destroy()
        if self.on_saved:
            self.on_saved()
