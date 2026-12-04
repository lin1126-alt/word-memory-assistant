"""数据层单元测试：使用临时数据库，不污染真实数据。

运行：python -m unittest test_db -v
"""

import os
import shutil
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

    def test_queue_contains_new_words(self):
        self.db.add_word("apple", "苹果")
        self.db.add_word("banana", "香蕉")
        self.assertEqual(len(self.db.review_queue()), 2)

    def test_daily_new_limit(self):
        self.db.set_setting("daily_new", 2)
        for i in range(5):
            self.db.add_word("w%d" % i, "词%d" % i)
        self.assertEqual(len(self.db.review_queue()), 2)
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


if __name__ == "__main__":
    unittest.main()
