from datetime import UTC, datetime, timedelta
from typing import List, Literal, Optional, Sequence, Union
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

import prefect.server.schemas as schemas
from prefect.server.concurrency.lease_storage import get_concurrency_lease_storage
from prefect.server.database import PrefectDBInterface, db_injector, orm_models
from prefect.server.events import clients
from prefect.server.events.schemas import lifecycle
from prefect.server.utilities.database import greatest, least
from prefect.settings import get_current_settings
from prefect.types._datetime import now


async def emit_concurrency_limit_v2_created_event(
    concurrency_limit: orm_models.ConcurrencyLimitV2,
) -> None:
    """Emit an event when a global concurrency limit is created."""
    async with clients.PrefectServerEventsClient() as events_client:
        await events_client.emit(
            lifecycle.concurrency_limit_v2_created_event(concurrency_limit, now("UTC"))
        )


async def emit_concurrency_limit_v2_updated_event(
    concurrency_limit: orm_models.ConcurrencyLimitV2,
) -> None:
    """Emit an event when a global concurrency limit is updated."""
    async with clients.PrefectServerEventsClient() as events_client:
        await events_client.emit(
            lifecycle.concurrency_limit_v2_updated_event(concurrency_limit, now("UTC"))
        )


async def emit_concurrency_limit_v2_deleted_event(
    concurrency_limit: orm_models.ConcurrencyLimitV2,
) -> None:
    """Emit an event when a global concurrency limit is deleted."""
    async with clients.PrefectServerEventsClient() as events_client:
        await events_client.emit(
            lifecycle.concurrency_limit_v2_deleted_event(concurrency_limit, now("UTC"))
        )


def active_slots_after_decay(db: PrefectDBInterface) -> ColumnElement[float]:
    # Active slots will decay at a rate of `slot_decay_per_second` per second.
    return greatest(
        0,
        db.ConcurrencyLimitV2.active_slots
        - sa.func.floor(
            db.ConcurrencyLimitV2.slot_decay_per_second
            * sa.func.date_diff_seconds(db.ConcurrencyLimitV2.updated)
        ),
    )


def deployment_claimed_slots(db: PrefectDBInterface) -> ColumnElement[int]:
    return (
        sa.select(sa.func.coalesce(sa.func.sum(db.DeploymentConcurrencyClaim.slots), 0))
        .where(
            db.DeploymentConcurrencyClaim.concurrency_limit_id
            == db.ConcurrencyLimitV2.id,
            db.DeploymentConcurrencyClaim.released.is_(False),
        )
        .scalar_subquery()
    )


def denied_slots_after_decay(db: PrefectDBInterface) -> ColumnElement[float]:
    """
    Calculate denied_slots after applying decay.

    Denied slots decay at a rate of `slot_decay_per_second` per second if it's
    greater than 0 (rate limits), otherwise for concurrency limits it decays at
    a rate based on clamped `avg_slot_occupancy_seconds`.

    The clamping matches the retry-after calculation to prevent denied_slots from
    accumulating when clients retry faster than the unclamped decay rate.
    """
    settings = get_current_settings()

    # Determine max_wait based on limit name prefix
    max_wait_for_limit = sa.case(
        (
            db.ConcurrencyLimitV2.name.like("tag:%"),
            sa.literal(settings.server.tasks.tag_concurrency_slot_wait_seconds),
        ),
        else_=sa.literal(
            settings.server.concurrency.maximum_concurrency_slot_wait_seconds
        ),
    )

    # Clamp avg_slot_occupancy_seconds with minimum bound to prevent division by zero
    clamped_occupancy = greatest(
        sa.literal(MINIMUM_OCCUPANCY_SECONDS_PER_SLOT),
        least(
            sa.cast(db.ConcurrencyLimitV2.avg_slot_occupancy_seconds, sa.Float),
            max_wait_for_limit,
        ),
    )

    # Calculate decay rate: use slot_decay_per_second for rate limits,
    # use 1/clamped_occupancy for concurrency limits
    decay_rate_per_second = sa.case(
        (
            db.ConcurrencyLimitV2.slot_decay_per_second > 0.0,
            db.ConcurrencyLimitV2.slot_decay_per_second,  # Rate limits - no clamping
        ),
        else_=(1.0 / clamped_occupancy),  # Concurrency limits - use clamped value
    )

    return greatest(
        0,
        db.ConcurrencyLimitV2.denied_slots
        - sa.func.floor(
            decay_rate_per_second
            * sa.func.date_diff_seconds(db.ConcurrencyLimitV2.updated)
        ),
    )


# OCCUPANCY_SAMPLES_MULTIPLIER is used to determine how many samples to use when
# calculating the average occupancy seconds per slot.
OCCUPANCY_SAMPLES_MULTIPLIER = 2

# MINIMUM_OCCUPANCY_SECONDS_PER_SLOT is used to prevent the average occupancy
# from dropping too low and causing divide by zero errors.
MINIMUM_OCCUPANCY_SECONDS_PER_SLOT = 0.1


@db_injector
async def create_concurrency_limit(
    db: PrefectDBInterface,
    session: AsyncSession,
    concurrency_limit: Union[
        schemas.actions.ConcurrencyLimitV2Create, schemas.core.ConcurrencyLimitV2
    ],
) -> orm_models.ConcurrencyLimitV2:
    model = db.ConcurrencyLimitV2(**concurrency_limit.model_dump())

    session.add(model)
    await session.flush()

    await emit_concurrency_limit_v2_created_event(model)

    return model


@db_injector
async def read_concurrency_limit(
    db: PrefectDBInterface,
    session: AsyncSession,
    concurrency_limit_id: Optional[UUID] = None,
    name: Optional[str] = None,
) -> Union[orm_models.ConcurrencyLimitV2, None]:
    if not concurrency_limit_id and not name:
        raise ValueError("Must provide either concurrency_limit_id or name")

    where = (
        db.ConcurrencyLimitV2.id == concurrency_limit_id
        if concurrency_limit_id
        else db.ConcurrencyLimitV2.name == name
    )
    query = sa.select(db.ConcurrencyLimitV2).where(where)
    result = await session.execute(query)
    return result.scalar()


@db_injector
async def read_all_concurrency_limits(
    db: PrefectDBInterface,
    session: AsyncSession,
    limit: int,
    offset: int,
) -> Sequence[orm_models.ConcurrencyLimitV2]:
    query = sa.select(db.ConcurrencyLimitV2).order_by(db.ConcurrencyLimitV2.name)

    if offset is not None:
        query = query.offset(offset)
    if limit is not None:
        query = query.limit(limit)

    result = await session.execute(query)
    return result.scalars().unique().all()


@db_injector
async def update_concurrency_limit(
    db: PrefectDBInterface,
    session: AsyncSession,
    concurrency_limit: schemas.actions.ConcurrencyLimitV2Update,
    concurrency_limit_id: Optional[UUID] = None,
    name: Optional[str] = None,
) -> bool:
    current_concurrency_limit = await read_concurrency_limit(
        session, concurrency_limit_id=concurrency_limit_id, name=name
    )
    if not current_concurrency_limit:
        return False

    if not concurrency_limit_id and not name:
        raise ValueError("Must provide either concurrency_limit_id or name")

    where = (
        db.ConcurrencyLimitV2.id == concurrency_limit_id
        if concurrency_limit_id
        else db.ConcurrencyLimitV2.name == name
    )

    values = concurrency_limit.model_dump(exclude_unset=True)
    if "active_slots" in values:
        # Explicit aggregate updates retain their historical behavior unless
        # they would erase slots owned by deployment leases.
        claimed_slots = deployment_claimed_slots(db)
        values["active_slots"] = sa.case(
            (values["active_slots"] < claimed_slots, claimed_slots),
            else_=values["active_slots"],
        )

    await session.execute(
        sa.update(db.ConcurrencyLimitV2).where(where).values(**values)
    )

    await session.refresh(current_concurrency_limit)
    await emit_concurrency_limit_v2_updated_event(current_concurrency_limit)
    return True


@db_injector
async def delete_concurrency_limit(
    db: PrefectDBInterface,
    session: AsyncSession,
    concurrency_limit_id: Optional[UUID] = None,
    name: Optional[str] = None,
) -> bool:
    if not concurrency_limit_id and not name:
        raise ValueError("Must provide either concurrency_limit_id or name")

    existing = await read_concurrency_limit(
        session, concurrency_limit_id=concurrency_limit_id, name=name
    )
    if existing is None:
        return False

    await emit_concurrency_limit_v2_deleted_event(existing)

    where = (
        db.ConcurrencyLimitV2.id == concurrency_limit_id
        if concurrency_limit_id
        else db.ConcurrencyLimitV2.name == name
    )
    await session.execute(sa.delete(db.ConcurrencyLimitV2).where(where))
    return True


@db_injector
async def bulk_read_concurrency_limits(
    db: PrefectDBInterface,
    session: AsyncSession,
    names: List[str],
) -> List[orm_models.ConcurrencyLimitV2]:
    # Get all existing concurrency limits in `names`.
    existing_query = sa.select(db.ConcurrencyLimitV2).where(
        db.ConcurrencyLimitV2.name.in_(names)
    )
    existing_limits = list((await session.execute(existing_query)).scalars().all())

    return existing_limits


@db_injector
async def bulk_increment_active_slots(
    db: PrefectDBInterface,
    session: AsyncSession,
    concurrency_limit_ids: List[UUID],
    slots: int,
) -> bool:
    active_slots = active_slots_after_decay(db)
    claimed_slots = deployment_claimed_slots(db)
    denied_slots = denied_slots_after_decay(db)

    query = (
        sa.update(db.ConcurrencyLimitV2)
        .where(
            sa.and_(
                db.ConcurrencyLimitV2.id.in_(concurrency_limit_ids),
                db.ConcurrencyLimitV2.active == True,  # noqa
                greatest(active_slots, claimed_slots) + slots
                <= db.ConcurrencyLimitV2.limit,
            )
        )
        .values(
            active_slots=greatest(active_slots, claimed_slots) + slots,
            denied_slots=denied_slots,
        )
    ).execution_options(synchronize_session=False)

    result = await session.execute(query)
    return result.rowcount == len(concurrency_limit_ids)


@db_injector
async def bulk_decrement_active_slots(
    db: PrefectDBInterface,
    session: AsyncSession,
    concurrency_limit_ids: List[UUID],
    slots: int,
    occupancy_seconds: Optional[float] = None,
) -> bool:
    # Deployment claims represent capacity that a generic global-concurrency
    # release does not own. Keep the aggregate counter at or above those claims.
    claimed_slots = deployment_claimed_slots(db)
    decayed_slots = active_slots_after_decay(db)
    query = (
        sa.update(db.ConcurrencyLimitV2)
        .where(
            sa.and_(
                db.ConcurrencyLimitV2.id.in_(concurrency_limit_ids),
                db.ConcurrencyLimitV2.active == True,  # noqa
            )
        )
        .values(
            active_slots=sa.case(
                (decayed_slots - slots < claimed_slots, claimed_slots),
                else_=decayed_slots - slots,
            ),
            denied_slots=denied_slots_after_decay(db),
        )
    )

    if occupancy_seconds:
        occupancy_seconds_per_slot = max(
            occupancy_seconds / slots, MINIMUM_OCCUPANCY_SECONDS_PER_SLOT
        )

        query = query.values(
            # Update the average occupancy seconds per slot as a weighted
            # average over the last `limit * OCCUPANCY_SAMPLE_MULTIPLIER` samples.
            avg_slot_occupancy_seconds=db.ConcurrencyLimitV2.avg_slot_occupancy_seconds
            + (
                occupancy_seconds_per_slot
                / (db.ConcurrencyLimitV2.limit * OCCUPANCY_SAMPLES_MULTIPLIER)
            )
            - (
                db.ConcurrencyLimitV2.avg_slot_occupancy_seconds
                / (db.ConcurrencyLimitV2.limit * OCCUPANCY_SAMPLES_MULTIPLIER)
            ),
        )

    result = await session.execute(query)
    return result.rowcount == len(concurrency_limit_ids)


@db_injector
async def create_deployment_concurrency_claim(
    db: PrefectDBInterface,
    session: AsyncSession,
    lease_id: UUID,
    concurrency_limit_id: UUID,
    slots: int,
) -> None:
    """Register deployment-owned slots in the same transaction as accounting."""
    await _lock_concurrency_limit_rows(db, session, [concurrency_limit_id])
    session.add(
        db.DeploymentConcurrencyClaim(
            lease_id=lease_id,
            concurrency_limit_id=concurrency_limit_id,
            slots=slots,
        )
    )
    await session.flush()


async def _lock_concurrency_limit_rows(
    db: PrefectDBInterface, session: AsyncSession, concurrency_limit_ids: Sequence[UUID]
) -> None:
    """Lock limit rows in a stable order before locking any deployment claim."""
    sorted_ids = sorted(set(concurrency_limit_ids))
    if not sorted_ids:
        return
    await session.execute(
        sa.select(db.ConcurrencyLimitV2.id)
        .where(db.ConcurrencyLimitV2.id.in_(sorted_ids))
        .order_by(db.ConcurrencyLimitV2.id)
        .with_for_update()
    )


async def _release_locked_deployment_claim(
    session: AsyncSession,
    claim: orm_models.DeploymentConcurrencyClaim,
    *,
    occupancy_seconds: Optional[float],
) -> bool:
    claim.released = True
    await session.flush()
    released = await bulk_decrement_active_slots(
        session=session,
        concurrency_limit_ids=[claim.concurrency_limit_id],
        slots=claim.slots,
        occupancy_seconds=occupancy_seconds,
    )
    if not released:
        raise RuntimeError(
            f"Failed to release deployment concurrency claim {claim.lease_id}"
        )
    return True


@db_injector
async def release_deployment_concurrency_claim(
    db: PrefectDBInterface,
    session: AsyncSession,
    lease_id: UUID,
    *,
    occupancy_seconds: Optional[float] = None,
) -> bool | None:
    """Release a claim once; None means non-deployment, False means already released."""
    claim = await session.scalar(
        sa.select(db.DeploymentConcurrencyClaim).where(
            db.DeploymentConcurrencyClaim.lease_id == lease_id
        )
    )
    if claim is None:
        return None

    await _lock_concurrency_limit_rows(db, session, [claim.concurrency_limit_id])
    claim = await session.scalar(
        sa.select(db.DeploymentConcurrencyClaim)
        .where(db.DeploymentConcurrencyClaim.lease_id == lease_id)
        .with_for_update()
    )
    if claim is None:
        return None
    if claim.released:
        return False

    return await _release_locked_deployment_claim(
        session,
        claim,
        occupancy_seconds=occupancy_seconds,
    )


@db_injector
async def renew_deployment_concurrency_claim(
    db: PrefectDBInterface,
    session: AsyncSession,
    lease_id: UUID,
    ttl: timedelta,
) -> bool | None:
    """Renew a deployment claim while serializing with release and expiry work."""
    claim = await session.scalar(
        sa.select(db.DeploymentConcurrencyClaim).where(
            db.DeploymentConcurrencyClaim.lease_id == lease_id
        )
    )
    if claim is None:
        return None
    await _lock_concurrency_limit_rows(db, session, [claim.concurrency_limit_id])
    claim = await session.scalar(
        sa.select(db.DeploymentConcurrencyClaim)
        .where(db.DeploymentConcurrencyClaim.lease_id == lease_id)
        .with_for_update()
    )
    if claim is None:
        return None
    if claim.released:
        return False

    renewed = await get_concurrency_lease_storage().renew_lease(lease_id, ttl)
    if renewed is None:
        renewed = await get_concurrency_lease_storage().read_lease(lease_id) is not None
    if renewed:
        return True

    await _release_locked_deployment_claim(
        session,
        claim,
        occupancy_seconds=None,
    )
    return False


@db_injector
async def expire_deployment_concurrency_claim(
    db: PrefectDBInterface,
    session: AsyncSession,
    lease_id: UUID,
    occupancy_seconds: Optional[float] = None,
) -> bool | Literal["released"] | None:
    """Recheck expiry under the claim lock and release the claim at most once."""
    lease = await get_concurrency_lease_storage().read_lease(lease_id)
    claim = await session.scalar(
        sa.select(db.DeploymentConcurrencyClaim).where(
            db.DeploymentConcurrencyClaim.lease_id == lease_id
        )
    )
    # Acquisition updates the limit row before it creates the external lease
    # and inserts the claim. Lock both known associations in sorted order so a
    # PostgreSQL reaper waits for acquisition and shares release's lock order.
    limit_ids = list(lease.resource_ids) if lease is not None else []
    if claim is not None:
        limit_ids.append(claim.concurrency_limit_id)
    await _lock_concurrency_limit_rows(db, session, limit_ids)

    claim = await session.scalar(
        sa.select(db.DeploymentConcurrencyClaim)
        .where(db.DeploymentConcurrencyClaim.lease_id == lease_id)
        .with_for_update()
    )
    if claim is None:
        return None
    if claim.released:
        return "released"

    # The initial read supplies resource IDs for locking. Its expiration may
    # be stale because renewal can occur while this transaction waits above.
    lease = await get_concurrency_lease_storage().read_lease(lease_id)
    if lease is not None and lease.expiration > datetime.now(UTC):
        return False

    return await _release_locked_deployment_claim(
        session,
        claim,
        occupancy_seconds=occupancy_seconds,
    )


@db_injector
async def bulk_update_denied_slots(
    db: PrefectDBInterface,
    session: AsyncSession,
    concurrency_limit_ids: List[UUID],
    slots: int,
) -> bool:
    query = (
        sa.update(db.ConcurrencyLimitV2)
        .where(
            sa.and_(
                db.ConcurrencyLimitV2.id.in_(concurrency_limit_ids),
                db.ConcurrencyLimitV2.active == True,  # noqa
            )
        )
        .values(denied_slots=denied_slots_after_decay(db) + slots)
    )

    result = await session.execute(query)
    return result.rowcount == len(concurrency_limit_ids)
