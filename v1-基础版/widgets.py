"""可复用的界面组件：按钮、卡片、输入框、编辑对话框。"""

import tkinter as tk
from tkinter import messagebox

from theme import (CARD, BORDER, PRIMARY, PRIMARY_DARK, GREEN, RED,
                   TEXT, MUTED, FONT, F_BODY, F_SMALL)


def make_button(parent, text, command, kind="primary", **kwargs):
    """统一风格的扁平按钮。kind 控制配色语义。"""
    palette = {
        "primary": (PRIMARY, "#FFFFFF", PRIMARY_DARK),
        "ghost": ("#EEF2F9", TEXT, "#E1E7F2"),
        "soft_green": ("#EAF6F0", GREEN, "#DCF0E6"),
        "soft_red": ("#FDEEEE", RED, "#F7DEDE"),
    }
    bg, fg, active_bg = palette.get(kind, palette["ghost"])
    btn = tk.Button(
        parent, text=text, command=command,
        bg=bg, fg=fg, activebackground=active_bg, activeforeground=fg,
        disabledforeground=MUTED, relief="flat", bd=0, cursor="hand2",
        font=(FONT, 11, "bold"), padx=18, pady=9, **kwargs
    )
    return btn


class Card(tk.Frame):
    """带 1 像素描边的白色卡片。"""

    def __init__(self, parent, **kwargs):
        kwargs.setdefault("bg", CARD)
        super().__init__(parent, highlightthickness=1,
                         highlightbackground=BORDER,
                         highlightcolor=BORDER, **kwargs)


class PlaceholderEntry(tk.Entry):
    """带占位提示文字的输入框。"""

    def __init__(self, parent, placeholder="", **kwargs):
        kwargs.setdefault("bg", CARD)
        kwargs.setdefault("relief", "flat")
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("font", F_BODY)
        kwargs.setdefault("fg", TEXT)
        kwargs.setdefault("insertbackground", TEXT)
        kwargs.setdefault("highlightthickness", 1)
        kwargs.setdefault("highlightbackground", BORDER)
        kwargs.setdefault("highlightcolor", PRIMARY)
        super().__init__(parent, **kwargs)
        self.placeholder = placeholder
        self._showing = False
        if placeholder:
            self._show_placeholder()
            self.bind("<FocusIn>", self._on_focus_in)
            self.bind("<FocusOut>", self._on_focus_out)

    def _show_placeholder(self):
        self._showing = True
        self.insert(0, self.placeholder)
        self.config(fg=MUTED)

    def _on_focus_in(self, _event=None):
        if self._showing:
            self.delete(0, "end")
            self.config(fg=TEXT)
            self._showing = False

    def _on_focus_out(self, _event=None):
        if not self.get().strip():
            self._show_placeholder()

    def value(self):
        return "" if self._showing else self.get().strip()


class WordDialog(tk.Toplevel):
    """新增 / 编辑单词的模态对话框。"""

    def __init__(self, parent, db, word=None, on_saved=None):
        super().__init__(parent)
        self.db = db
        self.word = word
        self.on_saved = on_saved

        self.title("编辑单词" if word else "新增单词")
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())

        self._build()
        self._center(parent.winfo_toplevel())
        self.grab_set()
        self.word_entry.focus_set()

    def _center(self, parent):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - h) // 3
        self.geometry("+%d+%d" % (max(0, x), max(0, y)))

    def _build(self):
        body = tk.Frame(self, bg=CARD)
        body.pack(fill="both", expand=True, padx=24, pady=20)

        self.word_entry = self._field(body, "单词", 0)
        self.phonetic_entry = self._field(body, "音标", 1)
        self.meaning_entry = self._field(body, "释义", 2)

        tk.Label(body, text="例句", bg=CARD, fg=MUTED,
                 font=F_SMALL).grid(row=6, column=0, sticky="w", pady=(8, 4))
        self.example_text = tk.Text(body, height=3, width=38, font=F_BODY,
                                    bg="#FAFBFD", fg=TEXT, relief="flat",
                                    highlightthickness=1,
                                    highlightbackground=BORDER,
                                    highlightcolor=PRIMARY, wrap="word",
                                    padx=8, pady=6)
        self.example_text.grid(row=7, column=0, columnspan=2, sticky="we")

        if self.word:
            self.word_entry.insert(0, self.word["word"])
            self.phonetic_entry.insert(0, self.word["phonetic"])
            self.meaning_entry.insert(0, self.word["meaning"])
            self.example_text.insert("1.0", self.word["example"])

        footer = tk.Frame(self, bg=CARD)
        footer.pack(fill="x", padx=24, pady=(0, 20))
        make_button(footer, "取消", self.destroy, kind="ghost").pack(side="right")
        make_button(footer, "保存", self._save).pack(side="right", padx=(0, 10))

        self.bind("<Return>", lambda e: self._save())
        self.bind("<Escape>", lambda e: self.destroy())

    def _field(self, parent, label, row):
        tk.Label(parent, text=label, bg=CARD, fg=MUTED, font=F_SMALL).grid(
            row=row * 2, column=0, sticky="w", pady=(8, 4))
        entry = tk.Entry(parent, width=40, font=F_BODY, bg="#FAFBFD", fg=TEXT,
                         relief="flat", highlightthickness=1,
                         highlightbackground=BORDER, highlightcolor=PRIMARY,
                         insertbackground=TEXT)
        entry.grid(row=row * 2 + 1, column=0, columnspan=2, sticky="we", ipady=6)
        return entry

    def _save(self):
        word = self.word_entry.get().strip()
        phonetic = self.phonetic_entry.get().strip()
        meaning = self.meaning_entry.get().strip()
        example = self.example_text.get("1.0", "end").strip()

        try:
            if self.word:
                self.db.update_word(self.word["id"], word=word, phonetic=phonetic,
                                    meaning=meaning, example=example)
            else:
                self.db.add_word(word, meaning, phonetic, example)
        except ValueError as exc:
            messagebox.showwarning("无法保存", str(exc), parent=self)
            return

        self.destroy()
        if self.on_saved:
            self.on_saved()
