"""数据访问层：词书、单词、复习记录与统计。

数据模型：
    books      词书（一本词书 = 一个学习单元，进度互相独立）
    words      单词，通过 book_id 归属某本词书
    review_log 每次作答的流水，用于统计
    settings   可调参数（当前词书、每日新词量等）

book_id 参数约定：
    查询类方法传 None 表示"全部词书"，写入类方法传 None 表示"当前词书"。
"""

import csv
import os
import sqlite3
from datetime import date, datetime, timedelta

from scheduler import EbbinghausScheduler, GOOD, HARD, AGAIN

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "words.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    description TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS words (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id     INTEGER REFERENCES books(id) ON DELETE CASCADE,
    word        TEXT    NOT NULL,
    phonetic    TEXT    NOT NULL DEFAULT '',
    meaning     TEXT    NOT NULL,
    example     TEXT    NOT NULL DEFAULT '',
    level       INTEGER NOT NULL DEFAULT 0,
    due_date    TEXT    NOT NULL,
    total_right INTEGER NOT NULL DEFAULT 0,
    total_wrong INTEGER NOT NULL DEFAULT 0,
    stage       INTEGER NOT NULL DEFAULT 1,
    round_fails INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL,
    UNIQUE(book_id, word)
);

CREATE TABLE IF NOT EXISTS review_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id      INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    reviewed_at  TEXT    NOT NULL,
    correct      INTEGER NOT NULL,
    level_before INTEGER NOT NULL,
    level_after  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

# 索引单独建：旧库要先补 book_id 列，建索引必须放在迁移之后
SCHEMA_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_words_due ON words(due_date);
CREATE INDEX IF NOT EXISTS idx_words_book ON words(book_id);
CREATE INDEX IF NOT EXISTS idx_log_date ON review_log(reviewed_at);
"""

DEFAULT_SETTINGS = {
    "daily_new": "20",
    "daily_review": "60",
}


class Database:

    def __init__(self, path=None):
        self.path = path or DEFAULT_DB_PATH
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self._init_settings()
        self._migrate_from_v2()
        self.conn.executescript(SCHEMA_INDEXES)
        self.conn.commit()

    # ------------------------------------------------------------------ 基础

    @staticmethod
    def _today():
        return date.today().isoformat()

    @staticmethod
    def _now():
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def close(self):
        self.conn.close()

    def _init_settings(self):
        with self.conn:
            for key, value in DEFAULT_SETTINGS.items():
                self.conn.execute(
                    "INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)",
                    (key, value))

    def _migrate_from_v2(self):
        """旧库无损升级：补 book_id，以及三关模式要用的 stage / round_fails。"""
        cols = [r["name"] for r in
                self.conn.execute("PRAGMA table_info(words)").fetchall()]
        if not cols:
            return

        if "book_id" not in cols:
            with self.conn:
                self.conn.execute(
                    "ALTER TABLE words ADD COLUMN book_id INTEGER "
                    "REFERENCES books(id) ON DELETE CASCADE")
                book_id = self.ensure_default_book()
                self.conn.execute(
                    "UPDATE words SET book_id = ? WHERE book_id IS NULL",
                    (book_id,))

        # 三关模式：stage 表示下一次要考第几关（1-3），round_fails 记本轮失败次数
        with self.conn:
            if "stage" not in cols:
                self.conn.execute(
                    "ALTER TABLE words ADD COLUMN stage INTEGER NOT NULL DEFAULT 1")
            if "round_fails" not in cols:
                self.conn.execute(
                    "ALTER TABLE words ADD COLUMN round_fails INTEGER NOT NULL DEFAULT 0")

    def get_setting(self, key, default=None):
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        with self.conn:
            self.conn.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, str(value)))

    def get_setting_int(self, key, default=0):
        try:
            return int(self.get_setting(key, default))
        except (TypeError, ValueError):
            return default

    # ------------------------------------------------------------------ 词书

    def ensure_default_book(self):
        """保证至少存在一本词书，返回其 id。"""
        row = self.conn.execute(
            "SELECT id FROM books ORDER BY id LIMIT 1").fetchone()
        if row:
            return row["id"]
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO books(name, description, created_at)"
                " VALUES(?, ?, ?)",
                ("示例词库", "首次运行时自动创建，可以删除或改名", self._now()))
        book_id = cur.lastrowid
        self.set_setting("current_book_id", book_id)
        return book_id

    def list_books(self):
        rows = self.conn.execute("""
            SELECT b.*,
                   (SELECT COUNT(*) FROM words w WHERE w.book_id = b.id)
                       AS word_count,
                   (SELECT COUNT(*) FROM words w
                     WHERE w.book_id = b.id
                       AND (w.total_right + w.total_wrong) > 0)
                       AS learned_count
            FROM books b ORDER BY b.id
        """).fetchall()
        return [dict(r) for r in rows]

    def get_book(self, book_id):
        row = self.conn.execute(
            "SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        return dict(row) if row else None

    def add_book(self, name, description=""):
        name = (name or "").strip()
        if not name:
            raise ValueError("词书名称不能为空")
        try:
            with self.conn:
                cur = self.conn.execute(
                    "INSERT INTO books(name, description, created_at)"
                    " VALUES(?, ?, ?)", (name, description.strip(), self._now()))
            return cur.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError("已存在同名词书「%s」" % name)

    def rename_book(self, book_id, name):
        name = (name or "").strip()
        if not name:
            raise ValueError("词书名称不能为空")
        try:
            with self.conn:
                self.conn.execute("UPDATE books SET name = ? WHERE id = ?",
                                  (name, book_id))
        except sqlite3.IntegrityError:
            raise ValueError("已存在同名词书「%s」" % name)

    def delete_book(self, book_id):
        was_current = self.current_book_id(safe=True) == book_id
        with self.conn:
            self.conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
        if was_current:
            row = self.conn.execute(
                "SELECT id FROM books ORDER BY id LIMIT 1").fetchone()
            self.set_setting("current_book_id", row["id"] if row else "")

    def current_book_id(self, safe=False):
        raw = self.get_setting("current_book_id")
        if raw:
            try:
                bid = int(raw)
                if self.get_book(bid):
                    return bid
            except (TypeError, ValueError):
                pass
        if safe:
            return None
        return self.ensure_default_book()

    def set_current_book(self, book_id):
        if self.get_book(book_id):
            self.set_setting("current_book_id", book_id)

    def reset_book_progress(self, book_id):
        """把某本词书的全部单词恢复成“新词”，并清掉它的作答流水。"""
        with self.conn:
            self.conn.execute(
                "DELETE FROM review_log WHERE word_id IN"
                " (SELECT id FROM words WHERE book_id = ?)", (book_id,))
            self.conn.execute(
                "UPDATE words SET level = 0, due_date = ?, total_right = 0,"
                " total_wrong = 0 WHERE book_id = ?",
                (self._today(), book_id))

    # ------------------------------------------------------------ 单词增删改

    def add_word(self, word, meaning, phonetic="", example="", book_id=None):
        word = (word or "").strip()
        meaning = (meaning or "").strip()
        if not word:
            raise ValueError("单词不能为空")
        if not meaning:
            raise ValueError("释义不能为空")
        book_id = book_id or self.current_book_id()
        try:
            with self.conn:
                cur = self.conn.execute(
                    "INSERT INTO words(book_id, word, phonetic, meaning,"
                    " example, level, due_date, created_at)"
                    " VALUES(?, ?, ?, ?, ?, 0, ?, ?)",
                    (book_id, word, phonetic.strip(), meaning,
                     example.strip(), self._today(), self._now()))
            return cur.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError("单词 “%s” 已经存在" % word)

    def update_word(self, word_id, word=None, phonetic=None, meaning=None,
                    example=None):
        row = self.get_word(word_id)
        if row is None:
            raise ValueError("单词不存在")

        new_word = row["word"] if word is None else word.strip()
        new_meaning = row["meaning"] if meaning is None else meaning.strip()
        if not new_word:
            raise ValueError("单词不能为空")
        if not new_meaning:
            raise ValueError("释义不能为空")

        try:
            with self.conn:
                self.conn.execute(
                    "UPDATE words SET word = ?, phonetic = ?, meaning = ?,"
                    " example = ? WHERE id = ?",
                    (new_word,
                     row["phonetic"] if phonetic is None else phonetic.strip(),
                     new_meaning,
                     row["example"] if example is None else example.strip(),
                     word_id))
        except sqlite3.IntegrityError:
            raise ValueError("单词 “%s” 已经存在" % new_word)

    def delete_word(self, word_id):
        with self.conn:
            self.conn.execute("DELETE FROM words WHERE id = ?", (word_id,))

    def get_word(self, word_id):
        row = self.conn.execute(
            "SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
        return dict(row) if row else None

    def list_words(self, keyword="", book_id=None):
        # 容错：允许 list_words(book_id) 这种只传词书 id 的写法
        if isinstance(keyword, int) and book_id is None:
            book_id, keyword = keyword, ""
        keyword = (keyword or "").strip()
        params = []
        sql = "SELECT * FROM words WHERE 1 = 1"
        if book_id is not None:
            sql += " AND book_id = ?"
            params.append(book_id)
        if keyword:
            sql += " AND (word LIKE ? OR meaning LIKE ?)"
            params.extend(["%" + keyword + "%"] * 2)
        sql += " ORDER BY id DESC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def total_count(self, book_id=None):
        if book_id is None:
            row = self.conn.execute(
                "SELECT COUNT(*) AS c FROM words").fetchone()
        else:
            row = self.conn.execute(
                "SELECT COUNT(*) AS c FROM words WHERE book_id = ?",
                (book_id,)).fetchone()
        return row["c"]

    def is_empty(self, book_id=None):
        return self.total_count(book_id) == 0

    # ------------------------------------------------------------------ 队列

    def new_learned_today(self, book_id=None):
        sql = ("SELECT COUNT(*) AS c FROM review_log l"
               " JOIN words w ON w.id = l.word_id"
               " WHERE substr(l.reviewed_at, 1, 10) = ? AND l.level_before = 0")
        params = [self._today()]
        if book_id is not None:
            sql += " AND w.book_id = ?"
            params.append(book_id)
        return self.conn.execute(sql, params).fetchone()["c"]

    def count_due_review(self, book_id=None):
        sql = ("SELECT COUNT(*) AS c FROM words WHERE due_date <= ?"
               " AND (total_right + total_wrong) > 0")
        params = [self._today()]
        if book_id is not None:
            sql += " AND book_id = ?"
            params.append(book_id)
        return self.conn.execute(sql, params).fetchone()["c"]

    def count_new_available(self, book_id=None):
        remaining = self.get_setting_int("daily_new", 20) - \
            self.new_learned_today(book_id)
        if remaining <= 0:
            return 0
        sql = ("SELECT COUNT(*) AS c FROM words WHERE due_date <= ?"
               " AND (total_right + total_wrong) = 0")
        params = [self._today()]
        if book_id is not None:
            sql += " AND book_id = ?"
            params.append(book_id)
        return min(remaining,
                   self.conn.execute(sql, params).fetchone()["c"])

    def review_queue(self, book_id=None):
        """今日复习队列：只含到期的老词，不含新词。"""
        sql = ("SELECT * FROM words WHERE due_date <= ?"
               " AND (total_right + total_wrong) > 0")
        params = [self._today()]
        if book_id is not None:
            sql += " AND book_id = ?"
            params.append(book_id)
        sql += " ORDER BY due_date, id"
        limit = self.get_setting_int("daily_review", 60)
        if limit > 0:
            sql += " LIMIT ?"
            params.append(limit)
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def today_target(self):
        """今日要通关的新词数量（用户设置的每日词量）。"""
        return self.get_setting_int("daily_new", 20)

    def new_done_today(self, book_id=None):
        """今天已经通关的新词个数（新词首次完成时 level_before 必为 0）。"""
        return self.new_learned_today(book_id)

    def pending_new_words(self, book_id=None, limit=8, exclude=()):
        """还没通关的新词（含已过 1-2 关在途的），按收录顺序。"""
        sql = ("SELECT * FROM words WHERE (total_right + total_wrong) = 0")
        params = []
        if book_id is not None:
            sql += " AND book_id = ?"
            params.append(book_id)
        if exclude:
            sql += " AND id NOT IN (%s)" % ",".join("?" * len(exclude))
            params.extend(list(exclude))
        sql += " ORDER BY id LIMIT ?"
        params.append(limit)
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def new_queue(self, book_id=None, limit=None):
        """兼容旧接口：返回今日还可推进的新词。"""
        done = self.new_done_today(book_id)
        target = self.today_target()
        if done >= target:
            return []
        if limit is None:
            limit = max(1, target - done)
        return self.pending_new_words(book_id, limit=limit)

    def set_stage(self, word_id, stage, fails=None):
        """更新三关进度。stage 取值 1-3，表示下一次要考第几关。"""
        with self.conn:
            if fails is None:
                self.conn.execute(
                    "UPDATE words SET stage = ? WHERE id = ?", (stage, word_id))
            else:
                self.conn.execute(
                    "UPDATE words SET stage = ?, round_fails = ? WHERE id = ?",
                    (stage, fails, word_id))

    def reset_stage(self, word_id):
        """本轮通关后把关卡进度归零，下次复习重新从第 1 关开始。"""
        with self.conn:
            self.conn.execute(
                "UPDATE words SET stage = 1, round_fails = 0 WHERE id = ?",
                (word_id,))

    def next_unlearned_word(self, book_id=None):
        """按顺序取下一个没学过的词，用于“暂时放下”后补词。"""
        sql = ("SELECT * FROM words WHERE due_date <= ?"
               " AND (total_right + total_wrong) = 0")
        params = [self._today()]
        if book_id is not None:
            sql += " AND book_id = ?"
            params.append(book_id)
        sql += " ORDER BY id LIMIT 1"
        row = self.conn.execute(sql, params).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------ 复习

    def record_review(self, word_id, correct):
        outcome = GOOD if correct else AGAIN
        return self.record_review_quality(word_id, outcome)

    def record_review_quality(self, word_id, outcome):
        row = self.get_word(word_id)
        if row is None:
            raise ValueError("单词不存在")

        old_level = row["level"]
        new_level, interval = EbbinghausScheduler.evaluate(old_level, outcome)
        due_date = (date.today() + timedelta(days=interval)).isoformat()
        is_right = 0 if outcome == AGAIN else 1

        with self.conn:
            self.conn.execute(
                "UPDATE words SET level = ?, due_date = ?, total_right = ?,"
                " total_wrong = ? WHERE id = ?",
                (new_level, due_date,
                 row["total_right"] + is_right,
                 row["total_wrong"] + (0 if is_right else 1),
                 word_id))
            self.conn.execute(
                "INSERT INTO review_log(word_id, reviewed_at, correct,"
                " level_before, level_after) VALUES(?, ?, ?, ?, ?)",
                (word_id, self._now(), is_right, old_level, new_level))
        return new_level, due_date

    # ------------------------------------------------------------------ 统计

    def today_stats(self, book_id=None):
        today = self._today()
        sql = ("SELECT COUNT(*) AS total,"
               " SUM(CASE WHEN l.correct = 1 THEN 1 ELSE 0 END) AS right_count"
               " FROM review_log l JOIN words w ON w.id = l.word_id"
               " WHERE substr(l.reviewed_at, 1, 10) = ?")
        params = [today]
        if book_id is not None:
            sql += " AND w.book_id = ?"
            params.append(book_id)
        row = self.conn.execute(sql, params).fetchone()

        reviewed = row["total"] or 0
        right = row["right_count"] or 0
        accuracy = round(right * 100.0 / reviewed, 1) if reviewed else 0.0
        return {
            "reviewed": reviewed,
            "right": right,
            "accuracy": accuracy,
            "due_review": self.count_due_review(book_id),
            "new_available": self.count_new_available(book_id),
            "total": self.total_count(book_id),
        }

    def last_days(self, days=7, book_id=None):
        today = date.today()
        start = today - timedelta(days=days - 1)
        sql = ("SELECT substr(l.reviewed_at, 1, 10) AS d, COUNT(*) AS c"
               " FROM review_log l JOIN words w ON w.id = l.word_id"
               " WHERE substr(l.reviewed_at, 1, 10) >= ?")
        params = [start.isoformat()]
        if book_id is not None:
            sql += " AND w.book_id = ?"
            params.append(book_id)
        sql += " GROUP BY d"
        counter = {r["d"]: r["c"]
                   for r in self.conn.execute(sql, params).fetchall()}

        result = []
        for i in range(days):
            day = start + timedelta(days=i)
            result.append(("%d/%d" % (day.month, day.day),
                           counter.get(day.isoformat(), 0)))
        return result

    def level_distribution(self, book_id=None):
        sql = "SELECT level, COUNT(*) AS c FROM words"
        params = []
        if book_id is not None:
            sql += " WHERE book_id = ?"
            params.append(book_id)
        sql += " GROUP BY level"
        counter = {r["level"]: r["c"]
                   for r in self.conn.execute(sql, params).fetchall()}
        return [(lv, counter.get(lv, 0))
                for lv in range(0, EbbinghausScheduler.max_level + 1)]

    # ------------------------------------------------------------------ 导入

    def import_csv(self, path, book_id=None):
        book_id = book_id or self.current_book_id()
        for encoding in ("utf-8-sig", "gbk"):
            try:
                with open(path, "r", encoding=encoding, newline="") as f:
                    return self._read_csv(f, book_id)
            except UnicodeDecodeError:
                continue
            except FileNotFoundError:
                raise ValueError("文件不存在：%s" % path)
        raise ValueError("无法识别文件编码，请另存为 UTF-8 编码的 CSV")

    def _read_csv(self, file_obj, book_id):
        added = 0
        skipped = 0
        for row in csv.reader(file_obj):
            cells = [c.strip() for c in row]
            if not cells or not any(cells):
                continue
            if cells[0].lower() in ("word", "单词", "英文", "vocabulary"):
                continue
            if len(cells) < 2:
                skipped += 1
                continue

            if len(cells) == 2:
                word, phonetic, meaning, example = cells[0], "", cells[1], ""
            elif len(cells) == 3:
                word, phonetic, meaning, example = (cells[0], cells[1],
                                                    cells[2], "")
            else:
                word, phonetic, meaning = cells[0], cells[1], cells[2]
                example = cells[3]

            if not word or not meaning:
                skipped += 1
                continue
            try:
                self.add_word(word, meaning, phonetic, example, book_id)
                added += 1
            except ValueError:
                skipped += 1
        return added, skipped
