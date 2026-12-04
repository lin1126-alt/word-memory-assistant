"""词书页：列表。点任意一本进入它的词库（book_detail）。"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from dpi import px
from theme import (BG, SURFACE, TEXT, TEXT_2, TEXT_3, GREEN, PRIMARY,
                   PRIMARY_SOFT, BORDER, F_H1, F_SMALL, font)
from widgets import Button, Card, Centered, Pill, draw_icon


def bind_card_click(widget, handler):
    """把点击事件铺满整张卡片。

    Tk 的事件不冒泡到父控件，所以必须逐个绑到卡片内的每个子控件上；
    按钮自己处理点击，要跳过。
    """
    if isinstance(widget, Button):
        return
    widget.bind("<Button-1>", handler)
    try:
        widget.configure(cursor="hand2")
    except tk.TclError:
        pass
    for child in widget.winfo_children():
        bind_card_click(child, handler)


class BooksPage(tk.Frame):

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self._build()

    # ------------------------------------------------------------------ 构建

    def _build(self):
        holder = Centered(self, 920)
        holder.pack(fill="both", expand=True)
        wrap = tk.Frame(holder.inner, bg=BG)
        wrap.pack(fill="both", expand=True, padx=px(28), pady=px(22))

        header = tk.Frame(wrap, bg=BG)
        header.pack(fill="x")
        titles = tk.Frame(header, bg=BG)
        titles.pack(side="left", anchor="w")
        tk.Label(titles, text="词书", bg=BG, fg=TEXT, font=F_H1).pack(anchor="w")
        tk.Label(titles, text="点任意一本查看它的词库，各书进度互相独立",
                 bg=BG, fg=TEXT_3, font=F_SMALL).pack(anchor="w",
                                                      pady=(px(4), 0))

        toolbar = tk.Frame(wrap, bg=BG)
        toolbar.pack(fill="x", pady=(px(16), px(12)))
        Button(toolbar, "导入词书", self.import_book, kind="primary",
               icon="import", height=38).pack(side="left")
        Button(toolbar, "新建空词书", self.create_empty, kind="ghost",
               icon="plus", height=38).pack(side="left", padx=(px(8), 0))
        self.count_pill = Pill(toolbar, text="", fg=PRIMARY, bg=PRIMARY_SOFT)
        self.count_pill.pack(side="right")

        holder2 = tk.Frame(wrap, bg=BG)
        holder2.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(holder2, bg=BG, highlightthickness=0, bd=0,
                                width=1)
        self.scroll = ttk.Scrollbar(holder2, orient="vertical",
                                    command=self.canvas.yview,
                                    style="Words.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.list_frame = tk.Frame(self.canvas, bg=BG)
        self._win = self.canvas.create_window((0, 0), window=self.list_frame,
                                              anchor="nw")
        self.list_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")))
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfig(self._win, width=e.width))
        for widget in (self.canvas, self.list_frame):
            widget.bind("<MouseWheel>", self._on_wheel)

    def _on_wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    # ------------------------------------------------------------------ 列表

    def on_show(self):
        self.refresh()

    def refresh(self):
        for child in self.list_frame.winfo_children():
            child.destroy()

        books = self.db.list_books()
        current = self.db.current_book_id(safe=True)

        for book in books:
            self._book_card(book, book["id"] == current)

        if not books:
            empty = tk.Frame(self.list_frame, bg=BG)
            empty.pack(pady=px(60))
            tk.Label(empty, text="还没有词书，点上方「导入词书」开始",
                     bg=BG, fg=TEXT_3, font=font(12)).pack()

        self.count_pill.set_text("%d 本词书" % len(books))

    def _book_card(self, book, is_current):
        card = Card(self.list_frame, radius=14, pad=16, height=88)
        card.pack(fill="x", pady=(0, px(10)), padx=(0, px(4)))
        body = card.body

        total = book["word_count"]
        learned = book["learned_count"]
        pct = int(round(learned * 100.0 / total)) if total else 0

        top = tk.Frame(body, bg=SURFACE)
        top.pack(fill="x")

        # 右侧：进入箭头 + 删除
        arrow = tk.Canvas(top, width=px(14), height=px(22), bg=SURFACE,
                          highlightthickness=0, bd=0)
        arrow.pack(side="right")
        draw_icon(arrow, "chevron", px(7), px(11), px(12), "#B9C3D6")

        Button(top, "删除", lambda b=book: self.delete_book(b),
               kind="soft_red", height=28, width=68,
               font_spec=font(10, True)).pack(side="right", padx=(0, px(10)))

        name_row = tk.Frame(top, bg=SURFACE)
        name_row.pack(side="left")
        tk.Label(name_row, text=book["name"], bg=SURFACE, fg=TEXT,
                 font=font(14, True)).pack(side="left")
        if is_current:
            tk.Label(name_row, text="使用中", bg="#E7F7EF", fg=GREEN,
                     font=font(9), padx=px(8), pady=px(2)).pack(
                         side="left", padx=(px(8), 0))

        bottom = tk.Frame(body, bg=SURFACE)
        bottom.pack(fill="x", pady=(px(7), 0))
        tk.Label(bottom, text="共 %d 词 · 已掌握 %d" % (total, learned),
                 bg=SURFACE, fg=TEXT_3, font=F_SMALL).pack(side="left")
        tk.Label(bottom, text="%d%%" % pct, bg=SURFACE, fg=PRIMARY,
                 font=font(12, True)).pack(side="right")

        # 整卡可点：进详情
        bind_card_click(card, lambda e, b=book["id"]: self.app.open_book(b))
        bind_card_click(body, lambda e, b=book["id"]: self.app.open_book(b))

    # ------------------------------------------------------------------ 操作

    def delete_book(self, book):
        if not messagebox.askyesno(
                "删除词书",
                "确定删除「%s」吗？\n其中的 %d 个单词会一并删除。"
                % (book["name"], book["word_count"]), parent=self):
            return
        self.db.delete_book(book["id"])
        self.refresh()
        self.app._update_home()

    def create_empty(self):
        name = self._ask_name("新建词书", "给这本词书起个名字：")
        if not name:
            return
        try:
            book_id = self.db.add_book(name)
        except ValueError as exc:
            messagebox.showwarning("无法创建", str(exc), parent=self)
            return
        self.refresh()
        self.app._update_home()
        self.app.open_book(book_id)

    def import_book(self):
        path = filedialog.askopenfilename(
            parent=self, title="选择 CSV 词库文件",
            filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")])
        if not path:
            return

        default = os.path.splitext(os.path.basename(path))[0]
        name = self._ask_name("导入词书", "词书名称：", default)
        if not name:
            return
        try:
            book_id = self.db.add_book(name)
        except ValueError as exc:
            messagebox.showwarning("无法导入", str(exc), parent=self)
            return

        try:
            added, skipped = self.db.import_csv(path, book_id)
        except ValueError as exc:
            messagebox.showerror("导入失败", str(exc), parent=self)
            return

        messagebox.showinfo(
            "导入完成",
            "「%s」新增 %d 个单词，跳过 %d 条（重复或格式不符）。"
            % (name, added, skipped), parent=self)
        self.refresh()
        self.app._update_home()
        self.app.open_book(book_id)

    def _ask_name(self, title, prompt, default=""):
        top = tk.Toplevel(self)
        top.title(title)
        top.configure(bg=SURFACE)
        top.resizable(False, False)
        top.transient(self.winfo_toplevel())
        top.grab_set()

        tk.Label(top, text=prompt, bg=SURFACE, fg=TEXT_2,
                 font=font(12)).pack(padx=px(24), pady=(px(20), px(8)),
                                     anchor="w")
        entry = tk.Entry(top, width=28, font=font(12), bg="#FAFBFD", fg=TEXT,
                         relief="flat", highlightthickness=px(1),
                         highlightbackground=BORDER, highlightcolor=PRIMARY,
                         insertbackground=TEXT)
        entry.pack(padx=px(24), ipady=px(6), fill="x")
        entry.insert(0, default)
        entry.select_range(0, "end")
        entry.focus_set()

        result = {"name": None}

        def confirm(_e=None):
            value = entry.get().strip()
            if value:
                result["name"] = value
                top.destroy()

        btns = tk.Frame(top, bg=SURFACE)
        btns.pack(fill="x", padx=px(24), pady=px(18))
        Button(btns, "取消", top.destroy, kind="ghost", height=34,
               width=80, font_spec=font(11)).pack(side="right")
        Button(btns, "确定", confirm, kind="primary", height=34,
               width=80, font_spec=font(11)).pack(side="right",
                                                  padx=(0, px(8)))
        entry.bind("<Return>", confirm)
        entry.bind("<Escape>", lambda e: top.destroy())

        top.update_idletasks()
        parent = self.winfo_toplevel()
        x = parent.winfo_rootx() + (parent.winfo_width() -
                                    top.winfo_width()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() -
                                    top.winfo_height()) // 3
        top.geometry("+%d+%d" % (max(0, x), max(0, y)))
        top.wait_window()
        return result["name"]
