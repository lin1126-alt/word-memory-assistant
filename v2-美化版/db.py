"""数据访问层：封装 SQLite 的建表、增删改查与统计聚合。

对外只暴露 Database 类，界面层不出现任何 SQL 语句。
"""

import csv
import os
import sqlite3
from datetime import date, datetime, timedelta

from scheduler import EbbinghausScheduler, GOOD, HARD, AGAIN

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "words.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS words (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    word        TEXT    NOT NULL UNIQUE,
    phonetic    TEXT    NOT NULL DEFAULT '',
    meaning     TEXT    NOT NULL,
    example     TEXT    NOT NULL DEFAULT '',
    level       INTEGER NOT NULL DEFAULT 0,
    due_date    TEXT    NOT NULL,
    total_right INTEGER NOT NULL DEFAULT 0,
    total_wrong INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL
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

CREATE INDEX IF NOT EXISTS idx_words_due  ON words(due_date);
CREATE INDEX IF NOT EXISTS idx_log_date   ON review_log(reviewed_at);
"""

DEFAULT_SETTINGS = {"daily_new": "20", "daily_review": "60"}


class Database:
    """单词库的持久化入口。"""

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
                    (key, value),
                )

    def get_setting(self, key, default=None):
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        with self.conn:
            self.conn.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, str(value)),
            )

    def get_setting_int(self, key, default=0):
        try:
            return int(self.get_setting(key, default))
        except (TypeError, ValueError):
            return default

    # ------------------------------------------------------------ 单词增删改查

    def add_word(self, word, meaning, phonetic="", example=""):
        """新增单词，重复则抛出 ValueError。返回新记录的 id。"""
        word = (word or "").strip()
        meaning = (meaning or "").strip()
        if not word:
            raise ValueError("单词不能为空")
        if not meaning:
            raise ValueError("释义不能为空")
        try:
            with self.conn:
                cur = self.conn.execute(
                    "INSERT INTO words(word, phonetic, meaning, example, level,"
                    " due_date, created_at) VALUES(?, ?, ?, ?, 0, ?, ?)",
                    (word, phonetic.strip(), meaning, example.strip(),
                     self._today(), self._now()),
                )
            return cur.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError("单词 “%s” 已经存在" % word)

    def update_word(self, word_id, word=None, phonetic=None, meaning=None,
                    example=None):
        """按字段更新，传 None 表示该字段不变。"""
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
                    (
                        new_word,
                        row["phonetic"] if phonetic is None else phonetic.strip(),
                        new_meaning,
                        row["example"] if example is None else example.strip(),
                        word_id,
                    ),
                )
        except sqlite3.IntegrityError:
            raise ValueError("单词 “%s” 已经存在" % new_word)

    def delete_word(self, word_id):
        with self.conn:
            self.conn.execute("DELETE FROM words WHERE id = ?", (word_id,))

    def get_word(self, word_id):
        row = self.conn.execute(
            "SELECT * FROM words WHERE id = ?", (word_id,)
        ).fetchone()
        return dict(row) if row else None

    def list_words(self, keyword=""):
        """按关键字（单词或释义）模糊查询，供词库管理页使用。"""
        keyword = (keyword or "").strip()
        if keyword:
            like = "%" + keyword + "%"
            rows = self.conn.execute(
                "SELECT * FROM words WHERE word LIKE ? OR meaning LIKE ?"
                " ORDER BY id DESC",
                (like, like),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM words ORDER BY id DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def total_count(self):
        return self.conn.execute("SELECT COUNT(*) AS c FROM words").fetchone()["c"]

    def is_empty(self):
        return self.total_count() == 0

    # ---------------------------------------------------------------- 复习队列

    def new_learned_today(self):
        """今天已经学过的新词数量（用于控制每日新词上限）。"""
        row = self.conn.execute(
            "SELECT COUNT(*) AS c FROM review_log "
            "WHERE substr(reviewed_at, 1, 10) = ? AND level_before = 0",
            (self._today(),),
        ).fetchone()
        return row["c"]

    def count_due_review(self):
        """已到期待复习的老词数量（不含新词）。"""
        row = self.conn.execute(
            "SELECT COUNT(*) AS c FROM words WHERE due_date <= ?"
            " AND (total_right + total_wrong) > 0",
            (self._today(),),
        ).fetchone()
        return row["c"]

    def count_new_available(self):
        """今天还可以学的新词数量（受每日上限约束）。"""
        remaining = self.get_setting_int("daily_new", 20) - self.new_learned_today()
        if remaining <= 0:
            return 0
        row = self.conn.execute(
            "SELECT COUNT(*) AS c FROM words WHERE due_date <= ?"
            " AND (total_right + total_wrong) = 0",
            (self._today(),),
        ).fetchone()
        return min(remaining, row["c"])

    def review_queue(self):
        """生成今日复习队列：先复习到期的老词，再补入限定数量的新词。"""
        today = self._today()
        queue = []

        review_rows = self.conn.execute(
            "SELECT * FROM words WHERE due_date <= ?"
            " AND (total_right + total_wrong) > 0 ORDER BY due_date, id",
            (today,),
        ).fetchall()
        queue.extend(dict(r) for r in review_rows)

        remaining = self.get_setting_int("daily_new", 20) - self.new_learned_today()
        if remaining > 0:
            new_rows = self.conn.execute(
                "SELECT * FROM words WHERE due_date <= ?"
                " AND (total_right + total_wrong) = 0 ORDER BY id LIMIT ?",
                (today, remaining),
            ).fetchall()
            queue.extend(dict(r) for r in new_rows)

        return queue

    def record_review(self, word_id, correct):
        """两档接口：True 记为 good，False 记为 again。保留兼容旧调用。"""
        outcome = (GOOD if correct
                   else AGAIN)
        return self.record_review_quality(word_id, outcome)

    def record_review_quality(self, word_id, outcome):
        """按记忆质量（good / hard / again）写入一次复习结果。

        返回 (新等级, 下次复习日期字符串)。
        """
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
                (
                    new_level,
                    due_date,
                    row["total_right"] + is_right,
                    row["total_wrong"] + (0 if is_right else 1),
                    word_id,
                ),
            )
            self.conn.execute(
                "INSERT INTO review_log(word_id, reviewed_at, correct,"
                " level_before, level_after) VALUES(?, ?, ?, ?, ?)",
                (word_id, self._now(), is_right, old_level, new_level),
            )
        return new_level, due_date

    # ------------------------------------------------------------------ 统计

    def today_stats(self):
        """今日概览数据。"""
        today = self._today()
        row = self.conn.execute(
            "SELECT COUNT(*) AS total,"
            " SUM(CASE WHEN correct = 1 THEN 1 ELSE 0 END) AS right_count"
            " FROM review_log WHERE substr(reviewed_at, 1, 10) = ?",
            (today,),
        ).fetchone()
        reviewed = row["total"] or 0
        right = row["right_count"] or 0
        accuracy = round(right * 100.0 / reviewed, 1) if reviewed else 0.0
        return {
            "reviewed": reviewed,
            "right": right,
            "accuracy": accuracy,
            "due_review": self.count_due_review(),
            "new_available": self.count_new_available(),
            "total": self.total_count(),
        }

    def last_days(self, days=7):
        """最近 N 天的复习量，返回 [(标签, 数量)]，按时间正序。"""
        today = date.today()
        start = today - timedelta(days=days - 1)
        rows = self.conn.execute(
            "SELECT substr(reviewed_at, 1, 10) AS d, COUNT(*) AS c"
            " FROM review_log WHERE substr(reviewed_at, 1, 10) >= ?"
            " GROUP BY d",
            (start.isoformat(),),
        ).fetchall()
        counter = {r["d"]: r["c"] for r in rows}

        result = []
        for i in range(days):
            day = start + timedelta(days=i)
            key = day.isoformat()
            result.append(("%d/%d" % (day.month, day.day), counter.get(key, 0)))
        return result

    def level_distribution(self):
        """各记忆等级的单词数量，返回 [(等级, 数量)]。"""
        rows = self.conn.execute(
            "SELECT level, COUNT(*) AS c FROM words GROUP BY level"
        ).fetchall()
        counter = {r["level"]: r["c"] for r in rows}
        return [(lv, counter.get(lv, 0)) for lv in range(0, EbbinghausScheduler.max_level + 1)]

    # ------------------------------------------------------------------ 导入

    def import_csv(self, path):
        """从 CSV 批量导入单词，返回 (成功条数, 跳过条数)。

        支持的列顺序：
            word, phonetic, meaning, example
            word, phonetic, meaning
            word, meaning
        首行如果是表头会自动跳过。
        """
        added = 0
        skipped = 0
        for encoding in ("utf-8-sig", "gbk"):
            try:
                with open(path, "r", encoding=encoding, newline="") as f:
                    added, skipped = self._read_csv(f)
                return added, skipped
            except UnicodeDecodeError:
                continue
            except FileNotFoundError:
                raise ValueError("文件不存在：%s" % path)
        raise ValueError("无法识别文件编码，请另存为 UTF-8 编码的 CSV")

    def _read_csv(self, file_obj):
        added = 0
        skipped = 0
        reader = csv.reader(file_obj)
        for row in reader:
            cells = [c.strip() for c in row]
            if not cells or not any(cells):
                continue
            head = cells[0].lower()
            if head in ("word", "单词", "英文", "vocabulary"):
                continue
            if len(cells) < 2:
                skipped += 1
                continue

            if len(cells) == 2:
                word, phonetic, meaning, example = cells[0], "", cells[1], ""
            elif len(cells) == 3:
                word, phonetic, meaning, example = cells[0], cells[1], cells[2], ""
            else:
                word, phonetic, meaning = cells[0], cells[1], cells[2]
                example = cells[3]

            if not word or not meaning:
                skipped += 1
                continue

            try:
                self.add_word(word, meaning, phonetic, example)
                added += 1
            except ValueError:
                skipped += 1
        return added, skipped
