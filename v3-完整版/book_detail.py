"""词书详情页：展示一本书里的单词，支持增删改与导入。

从词书列表点进来，顶部可以返回，也可以把这本书设为「当前学习」。
"""

import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

from dpi import px
from scheduler import LEVEL_LABELS
from theme import (BG, SURFACE, TEXT, TEXT_2, TEXT_3, GREEN, PRIMARY,
                   PRIMARY_SOFT, F_H1, F_SMALL, font)
from widgets import Button, Card, Centered, Input, Pill, WordDialog


def due_text(due_date):
    if not due_date:
        return "-"
    try:
        target = date.fromisoformat(due_date)
    except ValueError:
        return due_date
    delta = (target - date.today()).days
    if delta < 0:
        return "已逾期 %d 天" % (-delta)
    if delta == 0:
        return "今天"
    if delta == 1:
        return "明天"
    return "%d 天后" % delta


class BookDetailPage(tk.Frame):

    def __init__(self, parent, app, book_id):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self.book_id = book_id
        self.filtered = []
        self._build()

    # ------------------------------------------------------------------ 构建

    def _build(self):
        holder = Centered(self, 920)
        holder.pack(fill="both", expand=True)
        wrap = tk.Frame(holder.inner, bg=BG)
        wrap.pack(fill="both", expand=True, padx=px(28), pady=px(22))

        # 第一行：返回 + 书名 + 状态
        topbar = tk.Frame(wrap, bg=BG)
        topbar.pack(fill="x")

        Button(topbar, "", lambda: self.app.show_page("books"), kind="ghost",
               icon="back", height=34, width=46).pack(side="left")

        head = tk.Frame(topbar, bg=BG)
        head.pack(side="left", padx=(px(10), 0))
        self.title_label = tk.Label(head, text="", bg=BG, fg=TEXT, font=F_H1)
        self.title_label.pack(anchor="w")
        self.sub_label = tk.Label(head, text="", bg=BG, fg=TEXT_3,
                                  font=F_SMALL)
        self.sub_label.pack(anchor="w", pady=(px(3), 0))

        self.status_holder = tk.Frame(topbar, bg=BG)
        self.status_holder.pack(side="right")
        self.btn_current = Button(self.status_holder, "设为当前词书",
                                  self.set_current, kind="primary", height=34,
                                  font_spec=font(11, True))
        self.pill_current = Pill(self.status_holder, text="使用中",
                                 fg=GREEN, bg="#E7F7EF", height=30,
                                 font_spec=font(11, True))

        # 工具条
        toolbar = tk.Frame(wrap, bg=BG)
        toolbar.pack(fill="x", pady=(px(16), px(12)))

        self.search = Input(toolbar, placeholder="搜索单词或释义…", width=240)
        self.search.pack(side="left")
        self.search.bind_key("<KeyRelease>", lambda e: self.refresh())
        self.search.bind_key("<Return>", lambda e: self.refresh())

        Button(toolbar, "新增单词", self.add_word, kind="primary",
               icon="plus", height=38).pack(side="left", padx=(px(10), 0))
        Button(toolbar, "导入词表", self.import_csv, kind="ghost",
               icon="import", height=38).pack(side="left", padx=(px(8), 0))
        Button(toolbar, "删除", self.delete_selected, kind="soft_red",
               icon="trash", height=38).pack(side="left", padx=(px(8), 0))

        self.count_pill = Pill(toolbar, text="", fg=PRIMARY, bg=PRIMARY_SOFT)
        self.count_pill.pack(side="right")

        card = Card(wrap, radius=16, pad=16)
        card.pack(fill="both", expand=True)

        columns = ("word", "phonetic", "meaning", "level", "due", "record")
        self.tree = ttk.Treeview(card.body, columns=columns, show="headings",
                                 style="Words.Treeview", selectmode="extended")
        headings = {
            "word": ("单词", 120, False, "w"),
            "phonetic": ("音标", 118, False, "w"),
            "meaning": ("释义", 240, True, "w"),
            "level": ("记忆等级", 86, False, "center"),
            "due": ("下次复习", 88, False, "center"),
            "record": ("对/错", 66, False, "center"),
        }
        for col, (text, width, stretch, anchor) in headings.items():
            self.tree.heading(col, text=text, anchor=anchor)
            self.tree.column(col, width=px(width), minwidth=px(50),
                             anchor=anchor, stretch=stretch)

        scroll = ttk.Scrollbar(card.body, orient="vertical",
                               command=self.tree.yview,
                               style="Words.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)

        self.tree.tag_configure("odd", background="#FAFCFF")
        self.tree.bind("<Double-1>", self.edit_word)

    # ------------------------------------------------------------------ 刷新

    def on_show(self):
        self._refresh_status()
        self.refresh()

    def _refresh_status(self):
        book = self.db.get_book(self.book_id)
        if book is None:
            self.app.show_page("books")
            return

        self.title_label.config(text=book["name"])
        total = self.db.total_count(self.book_id)
        learned = book.get("learned_count", 0)
        self.sub_label.config(
            text="共 %d 词 · 已掌握 %d · 双击一行可编辑" % (total, learned))

        is_current = (self.db.current_book_id(safe=True) == self.book_id)
        self.btn_current.pack_forget()
        self.pill_current.pack_forget()
        if is_current:
            self.pill_current.pack()
        else:
            self.btn_current.pack()

    def refresh(self):
        keyword = self.search.value()
        self.filtered = self.db.list_words(keyword, self.book_id)
        self.tree.delete(*self.tree.get_children())

        for i, row in enumerate(self.filtered):
            level = row["level"]
            level_name = (LEVEL_LABELS[level] if 0 <= level < len(LEVEL_LABELS)
                          else str(level))
            tags = ("odd",) if i % 2 else ()
            self.tree.insert(
                "", "end", iid=str(row["id"]),
                values=(row["word"], row["phonetic"] or "—", row["meaning"],
                        level_name, due_text(row["due_date"]),
                        "%d / %d" % (row["total_right"], row["total_wrong"])),
                tags=tags)

        total = self.db.total_count(self.book_id)
        if keyword:
            self.count_pill.set_text("匹配 %d · 共 %d 词"
                                     % (len(self.filtered), total))
        else:
            self.count_pill.set_text("%d 个单词" % total)

    # ------------------------------------------------------------------ 操作

    def set_current(self):
        self.db.set_current_book(self.book_id)
        self._refresh_status()
        self.app._update_home()

    def add_word(self):
        WordDialog(self, self.db, book_id=self.book_id,
                   on_saved=self._after_change)

    def edit_word(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        word = self.db.get_word(int(selection[0]))
        if word:
            WordDialog(self, self.db, word=word, on_saved=self._after_change)

    def delete_selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("提示", "请先在列表中选中要删除的单词。",
                                parent=self)
            return
        if not messagebox.askyesno(
                "确认删除",
                "确定要删除选中的 %d 个单词吗？\n相关复习记录也会一并删除。"
                % len(selection), parent=self):
            return
        for iid in selection:
            self.db.delete_word(int(iid))
        self._after_change()

    def import_csv(self):
        path = filedialog.askopenfilename(
            parent=self, title="选择 CSV 词表文件",
            filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            added, skipped = self.db.import_csv(path, self.book_id)
        except ValueError as exc:
            messagebox.showerror("导入失败", str(exc), parent=self)
            return
        messagebox.showinfo(
            "导入完成",
            "新增 %d 个单词，跳过 %d 条（重复或格式不符）。"
            % (added, skipped), parent=self)
        self._after_change()

    def _after_change(self):
        self.refresh()
        self._refresh_status()
        self.app._update_home()
