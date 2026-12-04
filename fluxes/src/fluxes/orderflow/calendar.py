"""CME equity-index futures calendar, from config/sessions.yaml (exchange local time).

* regular trading hours (segment RTH), used to pick the silence threshold;
* scheduled closures (daily maintenance, weekend), so that the silence of a closed market is not
  reported as a feed failure;
* the trading day (it starts when the daily maintenance ends: Sunday evening counts for Monday).

Holidays and shortened sessions are NOT known (no verified calendar): a silence on a holiday is
reported, never explained away by a guess.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from datetime import time as clock_time
from typing import Final
from zoneinfo import ZoneInfo

from fluxes.config.models import CmeSessions
from fluxes.core.errors import ConfigurationError
from fluxes.core.time import datetime_to_ns, ns_to_zone

_DAYS: Final = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


@dataclass(frozen=True, slots=True)
class CmeCalendar:
    timezone: str
    rth_start: clock_time
    rth_end: clock_time
    maintenance_start: clock_time
    maintenance_end: clock_time
    week_open_day: int
    """Weekday index (Monday 0) of the weekly open."""
    week_open: clock_time
    week_close_day: int
    week_close: clock_time

    @classmethod
    def from_settings(cls, cme: CmeSessions) -> CmeCalendar:
        rth = cme.segments.get("RTH")
        if rth is None:
            raise ConfigurationError("sessions.yaml : le segment RTH des futures CME est absent")
        return cls(
            timezone=cme.timezone,
            rth_start=clock_time.fromisoformat(rth.start),
            rth_end=clock_time.fromisoformat(rth.end),
            maintenance_start=clock_time.fromisoformat(cme.daily_maintenance.start),
            maintenance_end=clock_time.fromisoformat(cme.daily_maintenance.end),
            week_open_day=_DAYS.index(cme.week_open.day),
            week_open=clock_time.fromisoformat(cme.week_open.time),
            week_close_day=_DAYS.index(cme.week_close.day),
            week_close=clock_time.fromisoformat(cme.week_close.time),
        )

    def is_rth(self, ts_ns: int) -> bool:
        local = ns_to_zone(ts_ns, self.timezone)
        return local.weekday() < 5 and self.rth_start <= local.time() < self.rth_end

    def trading_day(self, ts_ns: int) -> date:
        """The CME trading day of ``ts_ns``: from the end of the daily maintenance on the eve."""
        local = ns_to_zone(ts_ns, self.timezone)
        if local.time() >= self.maintenance_end:
            return local.date() + timedelta(days=1)
        return local.date()

    def closure_between(self, start_ns: int, end_ns: int) -> bool:
        """Whether a scheduled closure overlaps [start_ns, end_ns]."""
        zone = ZoneInfo(self.timezone)
        day = ns_to_zone(start_ns, self.timezone).date() - timedelta(days=7)
        last = ns_to_zone(end_ns, self.timezone).date()
        while day <= last:
            for closed_from, closed_to in self._closures_on(day, zone):
                if closed_from < end_ns and closed_to > start_ns:
                    return True
            day += timedelta(days=1)
        return False

    def _closures_on(self, day: date, zone: ZoneInfo) -> list[tuple[int, int]]:
        weekday = day.weekday()
        if weekday == self.week_close_day:
            to_open = (self.week_open_day - weekday) % 7 or 7
            begin = datetime.combine(day, self.week_close, tzinfo=zone)
            end = datetime.combine(day + timedelta(days=to_open), self.week_open, tzinfo=zone)
            return [(datetime_to_ns(begin), datetime_to_ns(end))]
        trading_week = (self.week_close_day - self.week_open_day) % 7
        if 0 < (weekday - self.week_open_day) % 7 < trading_week:
            begin = datetime.combine(day, self.maintenance_start, tzinfo=zone)
            end = datetime.combine(day, self.maintenance_end, tzinfo=zone)
            return [(datetime_to_ns(begin), datetime_to_ns(end))]
        return []
