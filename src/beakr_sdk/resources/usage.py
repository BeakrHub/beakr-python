"""Usage by person, project, model, day and key (``GET /v1/usage``)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import Any, Literal

from beakr_sdk._generated import operations as ops
from beakr_sdk._resource import MAX_PAGE_SIZE, M
from beakr_sdk.resources._base import Resource

#: The dimensions ``group_by`` combines.
Dimension = Literal["user", "project", "model", "day", "key"]


def _group_by(group_by: str | Sequence[str]) -> str:
    return group_by if isinstance(group_by, str) else ",".join(group_by)


def _when(value: str | date | datetime | None, *, end: bool = False) -> str | None:
    """An ISO bound. A day as ``end`` (a ``date``, or a ``YYYY-MM-DD`` string)
    includes that day, since the API's ``to`` is exclusive; a naive time is UTC."""
    if value is None:
        return None
    if isinstance(value, str):
        if not end or len(value) != 10:
            return value
        try:
            day = date.fromisoformat(value)
        except ValueError:
            return value
        return (day + timedelta(days=1)).isoformat()
    if end and not isinstance(value, datetime):
        return (value + timedelta(days=1)).isoformat()
    return value.isoformat()


class Usage(Resource[M]):
    """Who used Beakr, where and how much: reads, Knowledge writes, model calls and cost.

    Each row is one combination of the ``group_by`` dimensions (``user``,
    ``project``, ``model``, ``day``, ``key``; several together, as
    ``["user", "project", "day"]`` or ``"user,project,day"``) with
    ``active_users``, ``reads``, ``writes``, ``calls``, ``tokens`` and
    ``cost_usd``. ``scope="org"`` reports everyone (organization admins).

    ``start`` and ``end`` take a ``date``, a ``datetime`` (naive means UTC) or an
    ISO string; the window is whole UTC days, and an ``end`` given as a day (a
    ``date`` or ``"2026-12-07"``) includes that day.
    """

    def _call(
        self,
        *,
        group_by: str | Sequence[str],
        start: str | date | datetime | None,
        end: str | date | datetime | None,
        scope: Literal["self", "org"] | None,
        project_id: str | None,
        format: Literal["json", "csv"] | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        return ops.build_usage_get_usage(
            group_by=_group_by(group_by),
            from_=_when(start),
            to=_when(end, end=True),
            scope=scope,
            project_id=project_id,
            format=format,
            limit=limit,
            cursor=cursor,
        )

    def report(
        self,
        *,
        group_by: str | Sequence[str] = "day",
        start: str | date | datetime | None = None,
        end: str | date | datetime | None = None,
        scope: Literal["self", "org"] | None = None,
        project_id: str | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """One page of rows, with ``total`` over the whole window (default the last 30 days)."""
        return self._run(
            self._call(
                group_by=group_by,
                start=start,
                end=end,
                scope=scope,
                project_id=project_id,
                limit=limit,
                cursor=cursor,
            )
        )

    def rows(
        self,
        *,
        group_by: str | Sequence[str] = "day",
        start: str | date | datetime | None = None,
        end: str | date | datetime | None = None,
        scope: Literal["self", "org"] | None = None,
        project_id: str | None = None,
        page_size: int | None = None,
    ) -> Any:
        """Every row, following the cursor (an iterator; async on ``AsyncBeakr``).

        Each later page reads the window the first one resolved (the cursor
        carries it), so rows added meanwhile neither repeat nor go missing.
        """
        return self._iter(
            self._call(
                group_by=group_by,
                start=start,
                end=end,
                scope=scope,
                project_id=project_id,
                limit=page_size or MAX_PAGE_SIZE,
            )
        )

    def export_csv(
        self,
        *,
        group_by: str | Sequence[str] = "day",
        start: str | date | datetime | None = None,
        end: str | date | datetime | None = None,
        scope: Literal["self", "org"] | None = None,
        project_id: str | None = None,
    ) -> Any:
        """Every row as CSV text (``format=csv``), one line per row after a header."""
        call = self._call(
            group_by=group_by,
            start=start,
            end=end,
            scope=scope,
            project_id=project_id,
            format="csv",
        )
        return self._run(replace(call, response="text"))


__all__ = ["Dimension", "Usage"]
