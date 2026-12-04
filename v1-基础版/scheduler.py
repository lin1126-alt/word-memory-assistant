"""艾宾浩斯记忆曲线调度器。

核心思想：一个单词每被成功回忆一次，记忆保持时间就会变长，
因此下一次的复习间隔应当按 1、2、4、7、15、30、60 天递增；
如果回忆失败，说明记忆已经开始衰退，需要把间隔回退一级，尽早重来。
"""

from datetime import date, timedelta

# 每一阶段对应的复习间隔（天）。下标即记忆等级 level。
INTERVALS = [1, 2, 4, 7, 15, 30, 60]

# 最高等级：达到后不再继续拉长间隔，保持 60 天一轮的长期巩固。
MAX_LEVEL = len(INTERVALS) - 1

# 等级的中文称呼，用于界面展示
LEVEL_LABELS = ["新词"] + ["第 %d 阶" % i for i in range(1, MAX_LEVEL + 1)]


class EbbinghausScheduler:
    """封装记忆等级的升降规则，全部为无状态方法，便于单元测试。"""

    intervals = INTERVALS
    max_level = MAX_LEVEL

    @classmethod
    def next_level(cls, level, correct):
        """根据本次回忆结果计算新的记忆等级。

        level   : 当前等级（0 表示新词）
        correct : True 表示回忆正确，False 表示遗忘
        """
        if level < 0:
            level = 0
        if level > cls.max_level:
            level = cls.max_level

        if correct:
            # 答对：升级，最多到最高等级
            return min(level + 1, cls.max_level)
        # 答错：降级，但不清零，避免一次失误把长期记忆全部作废
        return max(level - 1, 0)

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
