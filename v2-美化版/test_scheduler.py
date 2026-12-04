"""艾宾浩斯调度算法的单元测试。

运行：python -m unittest test_scheduler -v
"""

import unittest
from datetime import date, timedelta

from scheduler import (EbbinghausScheduler, INTERVALS, MAX_LEVEL, LEVEL_LABELS,
                       GOOD, HARD, AGAIN)


class TestEbbinghausScheduler(unittest.TestCase):

    def test_interval_sequence(self):
        self.assertEqual(INTERVALS, [1, 2, 4, 7, 15, 30, 60])

    def test_level_labels_length(self):
        self.assertEqual(len(LEVEL_LABELS), MAX_LEVEL + 1)
        self.assertEqual(LEVEL_LABELS[0], "新词")

    def test_correct_promotes_level(self):
        self.assertEqual(EbbinghausScheduler.next_level(0, True), 1)
        self.assertEqual(EbbinghausScheduler.next_level(3, True), 4)

    def test_correct_caps_at_max_level(self):
        self.assertEqual(EbbinghausScheduler.next_level(MAX_LEVEL, True), MAX_LEVEL)

    def test_wrong_demotes_level(self):
        self.assertEqual(EbbinghausScheduler.next_level(4, False), 3)
        self.assertEqual(EbbinghausScheduler.next_level(0, False), 0)

    def test_invalid_level_is_clamped(self):
        self.assertEqual(EbbinghausScheduler.next_level(-5, True), 1)
        self.assertEqual(EbbinghausScheduler.next_level(99, True), MAX_LEVEL)

    def test_interval_of_bounds(self):
        self.assertEqual(EbbinghausScheduler.interval_of(0), 1)
        self.assertEqual(EbbinghausScheduler.interval_of(MAX_LEVEL), 60)
        self.assertEqual(EbbinghausScheduler.interval_of(-1), 1)
        self.assertEqual(EbbinghausScheduler.interval_of(100), 60)

    def test_next_due_date(self):
        today = date(2026, 12, 3)
        self.assertEqual(EbbinghausScheduler.next_due(0, today), today + timedelta(days=1))
        self.assertEqual(EbbinghausScheduler.next_due(2, today), today + timedelta(days=4))
        self.assertEqual(EbbinghausScheduler.next_due(MAX_LEVEL, today), today + timedelta(days=60))

    def test_describe(self):
        self.assertIn("新词", EbbinghausScheduler.describe(0))
        self.assertIn("7 天后", EbbinghausScheduler.describe(3))

    def test_full_memory_cycle(self):
        """连续答对 10 次，等级应当停在最高级而不是越界。"""
        level = 0
        for _ in range(10):
            level = EbbinghausScheduler.next_level(level, True)
        self.assertEqual(level, MAX_LEVEL)

    # ------------------------------------------------------ 三档记忆质量

    def test_good_promotes_and_lengthens(self):
        self.assertEqual(EbbinghausScheduler.evaluate(2, GOOD), (3, 7))

    def test_good_caps_at_max(self):
        self.assertEqual(EbbinghausScheduler.evaluate(MAX_LEVEL, GOOD),
                         (MAX_LEVEL, 60))

    def test_hard_keeps_level_but_shortens_interval(self):
        """本轮错过再答对：等级不动，下次按低一级间隔提前到来。"""
        level, interval = EbbinghausScheduler.evaluate(3, HARD)
        self.assertEqual(level, 3)
        self.assertEqual(interval, 4)      # 第 3 阶本应 7 天，提前到 4 天

    def test_hard_at_bottom_level(self):
        self.assertEqual(EbbinghausScheduler.evaluate(0, HARD), (0, 1))

    def test_again_demotes(self):
        self.assertEqual(EbbinghausScheduler.evaluate(3, AGAIN), (2, 4))

    def test_again_at_bottom_level(self):
        self.assertEqual(EbbinghausScheduler.evaluate(0, AGAIN), (0, 1))

    def test_outcome_constants(self):
        self.assertEqual((GOOD, HARD, AGAIN), ("good", "hard", "again"))


if __name__ == "__main__":
    unittest.main()
