"""数据层单元测试：使用临时数据库，不污染真实数据。

运行：python -m unittest test_db -v
"""

import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta

from db import Database
from scheduler import EbbinghausScheduler


class TestDatabase(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="wordtest_")
        self.db = Database(os.path.join(self.tmpdir, "test.db"))

    def tearDown(self):
        self.db.close()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    # ------------------------------------------------------------ 增删改查

    def test_add_and_get_word(self):
        wid = self.db.add_word("abandon", "放弃", "/əˈbændən/", "Never abandon hope.")
        word = self.db.get_word(wid)
        self.assertEqual(word["word"], "abandon")
        self.assertEqual(word["meaning"], "放弃")
        self.assertEqual(word["level"], 0)
        self.assertEqual(word["due_date"], date.today().isoformat())

    def test_add_duplicate_raises(self):
        self.db.add_word("apple", "苹果")
        with self.assertRaises(ValueError):
            self.db.add_word("apple", "苹果公司")

    def test_add_empty_raises(self):
        with self.assertRaises(ValueError):
            self.db.add_word("", "空")
        with self.assertRaises(ValueError):
            self.db.add_word("test", "")

    def test_update_word(self):
        wid = self.db.add_word("bank", "银行")
        self.db.update_word(wid, meaning="河岸；银行")
        self.assertEqual(self.db.get_word(wid)["meaning"], "河岸；银行")

    def test_update_to_duplicate_raises(self):
        self.db.add_word("cat", "猫")
        wid = self.db.add_word("dog", "狗")
        with self.assertRaises(ValueError):
            self.db.update_word(wid, word="cat")

    def test_delete_word(self):
        wid = self.db.add_word("temp", "临时")
        self.db.delete_word(wid)
        self.assertIsNone(self.db.get_word(wid))

    def test_list_words_search(self):
        self.db.add_word("apple", "苹果")
        self.db.add_word("banana", "香蕉")
        self.assertEqual(len(self.db.list_words()), 2)
        self.assertEqual(len(self.db.list_words("app")), 1)
        self.assertEqual(len(self.db.list_words("香蕉")), 1)

    # -------------------------------------------------------------- 复习队列

    def test_new_queue_order_and_review_queue_empty(self):
        self.db.add_word("apple", "苹果")
        self.db.add_word("banana", "香蕉")
        # 新词进新词队列，按收录顺序
        self.assertEqual([w["word"] for w in self.db.new_queue()],
                         ["apple", "banana"])
        # 新词不该出现在复习队列里
        self.assertEqual(self.db.review_queue(), [])

    def test_daily_new_limit(self):
        self.db.set_setting("daily_new", 2)
        for i in range(5):
            self.db.add_word("w%d" % i, "词%d" % i)
        self.assertEqual(len(self.db.new_queue()), 2)
        self.assertEqual(self.db.count_new_available(), 2)

    def test_record_review_promotes_and_schedules(self):
        wid = self.db.add_word("apple", "苹果")
        level, due = self.db.record_review(wid, correct=True)
        self.assertEqual(level, 1)
        expected = EbbinghausScheduler.next_due(1).isoformat()
        self.assertEqual(due, expected)
        self.assertEqual(self.db.get_word(wid)["total_right"], 1)

    def test_record_review_wrong_keeps_level_zero(self):
        wid = self.db.add_word("apple", "苹果")
        level, due = self.db.record_review(wid, correct=False)
        self.assertEqual(level, 0)
        self.assertEqual(due, (date.today() + timedelta(days=1)).isoformat())
        self.assertEqual(self.db.get_word(wid)["total_wrong"], 1)

    def test_reviewed_word_leaves_today_queue(self):
        """答对后复习日期被推后，今天不应该再出现在队列里。"""
        wid = self.db.add_word("apple", "苹果")
        self.db.record_review(wid, correct=True)
        words = [w["word"] for w in self.db.review_queue()]
        self.assertNotIn("apple", words)

    def test_wrong_answer_removes_from_today_queue(self):
        """答错后下次复习日期是明天，今天也不重复出现。"""
        wid = self.db.add_word("apple", "苹果")
        self.db.record_review(wid, correct=False)
        words = [w["word"] for w in self.db.review_queue()]
        self.assertNotIn("apple", words)

    # ------------------------------------------------------------------ 统计

    def test_today_stats(self):
        w1 = self.db.add_word("a", "甲")
        w2 = self.db.add_word("b", "乙")
        self.db.record_review(w1, correct=True)
        self.db.record_review(w2, correct=False)
        stats = self.db.today_stats()
        self.assertEqual(stats["reviewed"], 2)
        self.assertEqual(stats["right"], 1)
        self.assertEqual(stats["accuracy"], 50.0)
        self.assertEqual(stats["total"], 2)

    def test_last_days_length(self):
        data = self.db.last_days(7)
        self.assertEqual(len(data), 7)
        self.assertEqual(data[-1][0], "%d/%d" % (date.today().month, date.today().day))

    def test_level_distribution(self):
        wid = self.db.add_word("a", "甲")
        self.db.record_review(wid, correct=True)
        dist = dict(self.db.level_distribution())
        self.assertEqual(dist[1], 1)
        self.assertEqual(dist[0], 0)
        self.assertEqual(len(dist), EbbinghausScheduler.max_level + 1)

    # ------------------------------------------------------------------ 导入

    def test_import_csv_with_header(self):
        path = os.path.join(self.tmpdir, "in.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write("word,phonetic,meaning,example\n")
            f.write("abandon,/əˈbændən/,放弃,Do not abandon it.\n")
            f.write("ability,/əˈbɪləti/,能力,He has ability.\n")
            f.write("abandon,/x/重复词,dup\n")
        added, skipped = self.db.import_csv(path)
        self.assertEqual(added, 2)
        self.assertEqual(skipped, 1)
        self.assertEqual(self.db.total_count(), 2)

    def test_import_csv_two_columns(self):
        path = os.path.join(self.tmpdir, "in2.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write("apple,苹果\nbanana,香蕉\n")
        added, _ = self.db.import_csv(path)
        self.assertEqual(added, 2)

    def test_import_missing_file(self):
        with self.assertRaises(ValueError):
            self.db.import_csv(os.path.join(self.tmpdir, "nope.csv"))

    # --------------------------------------------------------------- settings

    def test_setting_roundtrip(self):
        self.assertEqual(self.db.get_setting_int("daily_new", 20), 20)
        self.db.set_setting("daily_new", 5)
        self.assertEqual(self.db.get_setting_int("daily_new"), 5)


    # ---------------------------------------------------------- 三档记忆质量

    def test_quality_good_promotes(self):
        wid = self.db.add_word("alpha", "甲")
        level, due = self.db.record_review_quality(wid, "good")
        self.assertEqual(level, 1)
        self.assertEqual(due, (date.today() + timedelta(days=2)).isoformat())

    def test_quality_hard_keeps_level(self):
        wid = self.db.add_word("beta", "乙")
        self.db.record_review_quality(wid, "good")
        self.db.record_review_quality(wid, "good")
        self.assertEqual(self.db.get_word(wid)["level"], 2)

        level, due = self.db.record_review_quality(wid, "hard")
        self.assertEqual(level, 2)                                 # 等级不变
        self.assertEqual(due, (date.today() + timedelta(days=2)).isoformat())

    def test_quality_hard_counts_as_right(self):
        wid = self.db.add_word("gamma", "丙")
        self.db.record_review_quality(wid, "hard")
        word = self.db.get_word(wid)
        self.assertEqual(word["total_right"], 1)
        self.assertEqual(word["total_wrong"], 0)

    def test_quality_again_demotes(self):
        wid = self.db.add_word("delta", "丁")
        self.db.record_review_quality(wid, "good")
        level, _due = self.db.record_review_quality(wid, "again")
        self.assertEqual(level, 0)
        self.assertEqual(self.db.get_word(wid)["total_wrong"], 1)

    def test_quality_writes_one_log_each(self):
        wid = self.db.add_word("eps", "戊")
        self.db.record_review_quality(wid, "good")
        self.db.record_review_quality(wid, "hard")
        rows = self.db.conn.execute(
            "SELECT COUNT(*) AS c FROM review_log WHERE word_id = ?",
            (wid,)).fetchone()
        self.assertEqual(rows["c"], 2)


    # ---------------------------------------------------------------- 词书

    def test_book_isolation(self):
        b1 = self.db.current_book_id()
        self.db.add_word("apple", "苹果")
        b2 = self.db.add_book("六级词汇")
        self.db.set_current_book(b2)
        self.db.add_word("apple", "苹果公司")     # 同名词，不同词书

        self.assertEqual(self.db.total_count(b1), 1)
        self.assertEqual(self.db.total_count(b2), 1)
        self.assertEqual(self.db.total_count(), 2)

    def test_switch_current_book(self):
        b1 = self.db.current_book_id()
        b2 = self.db.add_book("第二本")
        self.db.set_current_book(b2)
        self.assertEqual(self.db.current_book_id(), b2)
        self.db.set_current_book(b1)
        self.assertEqual(self.db.current_book_id(), b1)

    def test_duplicate_word_same_book_rejected(self):
        self.db.add_word("apple", "苹果")
        with self.assertRaises(ValueError):
            self.db.add_word("apple", "苹果公司")

    def test_delete_book_removes_its_words(self):
        b = self.db.add_book("临时词书")
        self.db.set_current_book(b)
        self.db.add_word("gone", "消失")
        self.db.delete_book(b)
        self.assertIsNone(self.db.get_book(b))
        self.assertEqual(self.db.total_count(b), 0)

    def test_reset_book_progress(self):
        b = self.db.current_book_id()
        wid = self.db.add_word("apple", "苹果")
        self.db.record_review_quality(wid, "good")
        self.assertEqual(self.db.get_word(wid)["level"], 1)
        self.assertEqual(self.db.today_stats()["reviewed"], 1)

        self.db.reset_book_progress(b)
        word = self.db.get_word(wid)
        self.assertEqual((word["level"], word["total_right"],
                          word["total_wrong"]), (0, 0, 0))
        self.assertEqual(self.db.today_stats()["reviewed"], 0)

    def test_next_unlearned_word(self):
        self.db.add_word("a", "甲")
        self.db.add_word("b", "乙")
        first = self.db.next_unlearned_word()
        self.assertEqual(first["word"], "a")
        self.db.record_review_quality(first["id"], "good")
        second = self.db.next_unlearned_word()
        self.assertEqual(second["word"], "b")

    def test_daily_new_counts_per_book(self):
        b1 = self.db.current_book_id()
        self.db.set_setting("daily_new", 2)
        for i in range(3):
            self.db.add_word("a%d" % i, "甲%d" % i)
        b2 = self.db.add_book("另一本")
        self.db.set_current_book(b2)
        self.db.add_word("b0", "乙0")

        self.assertEqual(len(self.db.new_queue(book_id=b1)), 2)
        self.assertEqual(len(self.db.new_queue(book_id=b2)), 1)


class TestMigration(unittest.TestCase):
    """旧版（v2）数据库升级：不能丢数据。"""

    OLD_SCHEMA = """
    CREATE TABLE words (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        word TEXT NOT NULL UNIQUE,
        phonetic TEXT NOT NULL DEFAULT '',
        meaning TEXT NOT NULL,
        example TEXT NOT NULL DEFAULT '',
        level INTEGER NOT NULL DEFAULT 0,
        due_date TEXT NOT NULL,
        total_right INTEGER NOT NULL DEFAULT 0,
        total_wrong INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    );
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """

    def test_upgrade_keeps_words_and_attaches_book(self):
        tmp = tempfile.mkdtemp(prefix="migrate_")
        path = os.path.join(tmp, "old.db")
        conn = sqlite3.connect(path)
        conn.executescript(self.OLD_SCHEMA)
        conn.execute(
            "INSERT INTO words(word, meaning, due_date, created_at, level,"
            " total_right) VALUES ('abandon', '放弃', '2026-12-01',"
            " '2026-12-01 10:00:00', 2, 2)")
        conn.execute(
            "INSERT INTO words(word, meaning, due_date, created_at)"
            " VALUES ('ability', '能力', '2026-12-01', '2026-12-01 10:00:00')")
        conn.commit()
        conn.close()

        db = Database(path)
        try:
            self.assertEqual(db.total_count(), 2)
            books = db.list_books()
            self.assertEqual(len(books), 1)
            self.assertEqual(books[0]["word_count"], 2)

            words = db.list_words()
            book_id = books[0]["id"]
            for w in words:
                self.assertEqual(w["book_id"], book_id)

            # 等级等学习进度也要保留
            abandon = [w for w in words if w["word"] == "abandon"][0]
            self.assertEqual(abandon["level"], 2)

            # 迁移后的库能正常继续学习
            self.assertEqual(db.current_book_id(), book_id)
            due = db.review_queue(book_id)
            self.assertEqual(len(due), 1)          # 已学过且已到期
            self.assertEqual(due[0]["word"], "abandon")
        finally:
            db.close()
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
