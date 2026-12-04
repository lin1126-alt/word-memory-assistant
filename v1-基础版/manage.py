"""词库管理页：搜索、增删改、CSV 批量导入。"""

import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

from scheduler import LEVEL_LABELS
from theme import BG, MUTED, TEXT, F_TITLE, F_SMALL
from widgets import Card, PlaceholderEntry, WordDialog, make_button


def due_text(due_date):
    """把 ISO 日期转成“明天 / 3 天后 / 已逾期”这样的口语描述。"""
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


class ManageFrame(tk.Frame):

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self._build()

    def _build(self):
        inner = tk.Frame(self, bg=BG)
        inner.pack(fill="both", expand=True, padx=30, pady=22)

        header = tk.Frame(inner, bg=BG)
        header.pack(fill="x")
        tk.Label(header, text="词库管理", bg=BG, fg=TEXT,
                 font=F_TITLE).pack(side="left")
        self.count_label = tk.Label(header, text="", bg=BG, fg=MUTED,
                                    font=F_SMALL)
        self.count_label.pack(side="right")

        toolbar = tk.Frame(inner, bg=BG)
        toolbar.pack(fill="x", pady=(14, 10))

        self.search_entry = PlaceholderEntry(toolbar, placeholder="搜索单词或释义…",
                                             width=26)
        self.search_entry.pack(side="left", ipady=6)
        self.search_entry.bind("<KeyRelease>", lambda e: self.refresh())
        self.search_entry.bind("<Return>", lambda e: self.refresh())

        make_button(toolbar, "新增单词", self.add_word).pack(side="left", padx=(10, 0))
        make_button(toolbar, "批量导入", self.import_csv,
                    kind="ghost").pack(side="left", padx=(8, 0))
        make_button(toolbar, "删除选中", self.delete_selected,
                    kind="soft_red").pack(side="left", padx=(8, 0))

        tip = tk.Label(toolbar, text="双击一行可直接编辑", bg=BG, fg=MUTED,
                       font=F_SMALL)
        tip.pack(side="right")

        card = Card(inner)
        card.pack(fill="both", expand=True)

        columns = ("word", "phonetic", "meaning", "level", "due", "record")
        self.tree = ttk.Treeview(card, columns=columns, show="headings",
                                 style="Word.Treeview", selectmode="extended")
        headings = {
            "word": ("单词", 118, False),
            "phonetic": ("音标", 112, False),
            "meaning": ("释义", 236, True),
            "level": ("记忆等级", 84, False),
            "due": ("下次复习", 88, False),
            "record": ("对 / 错", 72, False),
        }
        for col, (text, width, stretch) in headings.items():
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, minwidth=60,
                             anchor="center" if col != "meaning" else "w",
                             stretch=stretch)

        scroll = ttk.Scrollbar(card, orient="vertical", command=self.tree.yview,
                               style="Word.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", pady=2)
        self.tree.pack(side="left", fill="both", expand=True, padx=(2, 0), pady=2)

        self.tree.tag_configure("odd", background="#FAFBFD")
        self.tree.bind("<Double-1>", self.edit_word)

    # ------------------------------------------------------------------ 刷新

    def on_show(self):
        self.refresh()

    def refresh(self):
        keyword = self.search_entry.value()
        rows = self.db.list_words(keyword)
        self.tree.delete(*self.tree.get_children())

        for i, row in enumerate(rows):
            level = row["level"]
            level_name = LEVEL_LABELS[level] if 0 <= level < len(LEVEL_LABELS) else str(level)
            tags = []
            if i % 2 == 1:
                tags.append("odd")

            self.tree.insert(
                "", "end", iid=str(row["id"]),
                values=(row["word"], row["phonetic"] or "-", row["meaning"],
                        level_name, due_text(row["due_date"]),
                        "%d / %d" % (row["total_right"], row["total_wrong"])),
                tags=tuple(tags),
            )

        total = self.db.total_count()
        if keyword:
            self.count_label.config(text="匹配 %d 条 · 词库共 %d 词" % (len(rows), total))
        else:
            self.count_label.config(text="词库共 %d 词" % total)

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
            messagebox.showinfo("提示", "请先在列表中选中要删除的单词。", parent=self)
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
            "成功导入 %d 个单词。\n跳过 %d 条（重复或格式不符）。" % (added, skipped),
            parent=self)
        self._after_change()

    def _after_change(self):
        self.refresh()
        self.app._update_footer()
