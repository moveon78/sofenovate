from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class ReviewSchedule:
    stage: int
    interval_minutes: int
    next_review_at: datetime
    lapse_increment: int = 0
    completed: bool = False


class ReviewScheduler:
    """Deterministic spaced-review rules; AI never controls review timing."""

    INTERVALS_MINUTES = (10, 24 * 60, 3 * 24 * 60, 7 * 24 * 60, 14 * 24 * 60, 30 * 24 * 60)

    def schedule(self, stage: int, rating: str, is_correct: bool | None, now: datetime | None = None) -> ReviewSchedule:
        now = now or datetime.utcnow()
        stage = max(0, min(int(stage or 0), len(self.INTERVALS_MINUTES) - 1))
        rating = (rating or "mastered").lower()
        if is_correct is False or rating == "forgot":
            return self._at_stage(0, now, lapse_increment=1)
        if rating == "difficult":
            next_stage = min(stage + 1, len(self.INTERVALS_MINUTES) - 1)
            interval = max(self.INTERVALS_MINUTES[stage], int(self.INTERVALS_MINUTES[next_stage] * 0.7))
            return ReviewSchedule(next_stage, interval, now + timedelta(minutes=interval))
        jump = 2 if rating == "easy" else 1
        next_stage = min(stage + jump, len(self.INTERVALS_MINUTES) - 1)
        completed = stage == len(self.INTERVALS_MINUTES) - 1 and rating in {"mastered", "easy"}
        return self._at_stage(next_stage, now, completed=completed)

    def _at_stage(self, stage: int, now: datetime, lapse_increment: int = 0, completed: bool = False) -> ReviewSchedule:
        interval = self.INTERVALS_MINUTES[stage]
        return ReviewSchedule(stage, interval, now + timedelta(minutes=interval), lapse_increment, completed)
