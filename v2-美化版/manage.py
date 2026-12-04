"""词库管理页：搜索、增删改、CSV 导入。"""

import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

from dpi import px
from scheduler import LEVEL_LABELS
from theme import (BG, SURFACE, TEXT, TEXT_2, TEXT_3, PRIMARY, PRIMARY_SOFT,
                   F_H1, F_SMALL, font)
from widgets import Button, Card, Input, Pill, WordDialog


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


class ManagePage(tk.Frame):

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self.filtered = []
        self._build()

    def _build(self):
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True, padx=px(28), pady=px(22))

        header = tk.Frame(wrap, bg=BG)
        header.pack(fill="x")
        titles = tk.Frame(header, bg=BG)
        titles.pack(side="left", anchor="w")
        tk.Label(titles, text="词库管理", bg=BG, fg=TEXT,
                 font=F_H1).pack(anchor="w")
        tk.Label(titles, text="双击任意一行可以修改单词内容", bg=BG, fg=TEXT_3,
                 font=F_SMALL).pack(anchor="w", pady=(px(4), 0))
        self.count_pill = Pill(header, text="", fg=PRIMARY, bg=PRIMARY_SOFT)
        self.count_pill.pack(side="right", anchor="e", pady=(px(8), 0))

        toolbar = tk.Frame(wrap, bg=BG)
        toolbar.pack(fill="x", pady=(px(16), px(12)))

        self.search = Input(toolbar, placeholder="搜索单词或释义…", width=240)
        self.search.pack(side="left")
        self.search.bind_key("<KeyRelease>", lambda e: self.refresh())
        self.search.bind_key("<Return>", lambda e: self.refresh())

        Button(toolbar, "新增单词", self.add_word, kind="primary",
               icon="plus", height=38).pack(side="left", padx=(px(10), 0))
        Button(toolbar, "批量导入", self.import_csv, kind="ghost",
               icon="import", height=38).pack(side="left", padx=(px(8), 0))
        Button(toolbar, "删除", self.delete_selected, kind="soft_red",
               icon="trash", height=38).pack(side="left", padx=(px(8), 0))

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
        self.refresh()

    def refresh(self):
        keyword = self.search.value()
        self.filtered = self.db.list_words(keyword)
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

        total = self.db.total_count()
        if keyword:
            self.count_pill.set_text("匹配 %d · 共 %d 词"
                                     % (len(self.filtered), total))
        else:
            self.count_pill.set_text("%d 个单词" % total)

    # ------------------------------------------------------------------ 操作

    def add_word(self):
        WordDialog(self, self.db, on_saved=self._after_change)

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
            parent=self, title="选择 CSV 词库文件",
            filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            added, skipped = self.db.import_csv(path)
        except ValueError as exc:
            messagebox.showerror("导入失败", str(exc), parent=self)
            return
        messagebox.showinfo(
            "导入完成",
            "成功导入 %d 个单词。\n跳过 %d 条（重复或格式不符）。"
            % (added, skipped), parent=self)
        self._after_change()

    def _after_change(self):
        self.refresh()
        self.app._update_footer()
