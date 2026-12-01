"""Monthly energy report for the Hotel OS, E-40 energy.period_reported (SB6 follow-up, hub b62)."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform.outbox_event import OutboxEvent
from app.services.integration import energy_report, occupancy
from app.services.twin import rooms, templates
from tests.factories import create_property


async def test_the_previous_month_is_reported_once(db: AsyncSession) -> None:
    prop = await create_property(db)
    room_type = await templates.create_room_type(
        db, prop, code="STD", name="Standard", standard_points=True
    )
    await rooms.rollout(db, prop, room_type, ["101"])
    await occupancy.save_link(
        db,
        prop,
        hotel_os_property_code="X",
        enabled=True,
        comfort_setpoint=21,
        eco_setpoint=17,
        energy_price_eur_per_kwh=Decimal("0.30"),
    )
    room = await rooms.get_room(db, prop, "101")
    for at, value in (
        (datetime(2026, 10, 2, 10, tzinfo=UTC), 100.0),
        (datetime(2026, 10, 20, 10, tzinfo=UTC), 130.0),
    ):
        await rooms.simulate_inputs(
            db, room, window=None, presence=None, values={"heat_meter": value}, now=at
        )

    now = datetime(2026, 11, 12, 8, tzinfo=UTC)
    assert await energy_report.report_due(db, prop, now=now) == "2026-10"
    assert await energy_report.report_due(db, prop, now=now) is None

    rows = (
        (
            await db.execute(
                select(OutboxEvent).where(
                    OutboxEvent.topic == "energy", OutboxEvent.entity_code == f"{prop.code}/2026-10"
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(rows) == 1
    payload = rows[0].payload
    assert rows[0].event_type == "period_reported"
    assert payload["catalogue_id"] == "E-40"
    assert payload["period"] == "2026-10"
    assert payload["kwh_total"] == 30.0
    assert payload["occupied_nights"] == 0
    assert payload["price_eur_per_kwh"] == "0.3000"
    assert payload["cost_eur"] == "9.00"
