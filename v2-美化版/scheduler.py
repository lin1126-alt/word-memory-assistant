"""艾宾浩斯记忆曲线调度器。

核心思想：一个单词每被成功回忆一次，记忆保持时间就会变长，
因此下一次的复习间隔应当按 1、2、4、7、15、30、60 天递增；
如果回忆失败，说明记忆已经开始衰退，需要把间隔回退一级，尽早重来。

记忆质量分三档（对应学习页的交互）：
    good  —— 本轮第一次判断就是"认识"，确实记住了 → 升级
    hard  —— 本轮曾判为"不认识"，重排后最终答"认识"
             → 等级不升，但下次复习按低一级的间隔提前到来
    again —— 始终没记住（被"暂时放下"跳过） → 降级
"""

from datetime import date, timedelta

# 每一阶段对应的复习间隔（天）。下标即记忆等级 level。
INTERVALS = [1, 2, 4, 7, 15, 30, 60]

# 最高等级：达到后不再继续拉长间隔，保持 60 天一轮的长期巩固。
MAX_LEVEL = len(INTERVALS) - 1

# 等级的中文称呼，用于界面展示
LEVEL_LABELS = ["新词"] + ["第 %d 阶" % i for i in range(1, MAX_LEVEL + 1)]

# 记忆质量三档
GOOD = "good"
HARD = "hard"
AGAIN = "again"


class EbbinghausScheduler:
    """封装记忆等级的升降规则，全部为无状态方法，便于单元测试。"""

    intervals = INTERVALS
    max_level = MAX_LEVEL

    @classmethod
    def evaluate(cls, level, outcome):
        """根据本次记忆质量，返回 (新等级, 复习间隔天数)。

        hard 只缩短间隔、不改等级：这个词还不牢，但也不该因为
        一次犹豫就把它打回原形。
        """
        level = max(0, min(level, cls.max_level))

        if outcome == GOOD:
            new_level = min(level + 1, cls.max_level)
            return new_level, cls.intervals[new_level]

        if outcome == HARD:
            # 等级原地不动，下次按低一级的间隔提前复习
            return level, cls.intervals[max(0, level - 1)]

        # again：降一级
        new_level = max(level - 1, 0)
        return new_level, cls.intervals[new_level]

    @classmethod
    def next_level(cls, level, correct):
        """两档接口，保留给旧代码与旧测试使用。"""
        outcome = GOOD if correct else AGAIN
        return cls.evaluate(level, outcome)[0]

    @classmethod
    def interval_of(cls, level):
        """返回该等级对应的复习间隔天数。"""
        level = max(0, min(level, cls.max_level))
        return cls.intervals[level]

    @classmethod
    def next_due(cls, level, today=None):
        """返回该等级下一次应当复习的日期。"""
        if today is None:
            today = date.today()
        return today + timedelta(days=cls.interval_of(level))

    @classmethod
    def describe(cls, level):
        """返回用于界面提示的文字，例如 “第 2 阶 · 4 天后再复习”。"""
        level = max(0, min(level, cls.max_level))
        return "%s · %d 天后再复习" % (LEVEL_LABELS[level], cls.interval_of(level))
