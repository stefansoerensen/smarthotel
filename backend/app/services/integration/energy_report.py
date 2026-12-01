"""Monthly energy report, E-40 ``energy.period_reported`` (hub b62, x20).

In the first job round of a month the previous month of every property is summed once from the
nights (ADR-0008) and written to the outbox; the Hotel OS reads it through the v2 feed.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.energy import aggregate
from app.services.integration import occupancy
from app.services.platform import events

if TYPE_CHECKING:
    from app.models.estate.property import Property


def previous_month(today: date) -> tuple[date, date]:
    """First and last day of the month before ``today``."""
    last = today.replace(day=1) - timedelta(days=1)
    return last.replace(day=1), last


async def report_due(session: AsyncSession, prop: Property, *, now: datetime) -> str | None:
    """Emit the report of the previous month if it is not there yet; returns its period."""
    first, last = previous_month(now.astimezone(ZoneInfo(prop.time_zone)).date())
    period = first.strftime("%Y-%m")
    entity = f"{prop.code}/{period}"
    if await events.exists(
        session, topic="energy", event_type="period_reported", entity_code=entity
    ):
        return None
    nights = await aggregate.nights(session, prop, first=first, last=last)
    kwh_total = round(sum(n.kwh for n in nights), 3)
    occupied = [n for n in nights if n.occupied]
    kwh_occupied = round(sum(n.kwh for n in occupied), 3)
    link = await occupancy.find_link(session, prop)
    price = link.energy_price_eur_per_kwh if link is not None else None
    await events.emit(
        session,
        topic="energy",
        event_type="period_reported",
        entity_code=entity,
        property_code=prop.code,
        payload={
            "catalogue_id": "E-40",
            "period": period,
            "kwh_total": kwh_total,
            "occupied_nights": len(occupied),
            "kwh_per_occupied_night": (
                round(kwh_occupied / len(occupied), 3) if occupied else None
            ),
            "price_eur_per_kwh": str(price) if price is not None else None,
            "cost_eur": aggregate.money(kwh_total, price),
        },
    )
    return period
