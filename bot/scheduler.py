"""Daily autopost jobs, restored from the database on startup."""
from __future__ import annotations

from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .services import ContentService


class AutoPoster:
    def __init__(self, service: ContentService, bot: Any, timezone: str):
        self.service, self.bot = service, bot
        self.scheduler = AsyncIOScheduler(timezone=timezone)

    def _job_id(self, schedule_id: int) -> str:
        return f"autopost-{schedule_id}"

    def add(self, schedule_id: int, hhmm: str, topic: str, author_id: int) -> None:
        hh, mm = (int(x) for x in hhmm.split(":"))
        self.scheduler.add_job(
            self.service.autopost, CronTrigger(hour=hh, minute=mm),
            args=[self.bot, schedule_id, topic, author_id],
            id=self._job_id(schedule_id), replace_existing=True, misfire_grace_time=600,
        )

    def remove(self, schedule_id: int) -> None:
        if self.scheduler.get_job(self._job_id(schedule_id)):
            self.scheduler.remove_job(self._job_id(schedule_id))

    def restore(self) -> int:
        items = self.service.storage.schedules()
        for s in items:
            self.add(s.id, s.hhmm, s.topic, s.author_id)
        return len(items)

    def start(self) -> None:
        self.scheduler.start()
