"""
The Repossessor service. Handles reconciliation of expired concurrency leases.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from docket import CurrentDocket, Depends, Docket, Logged, Perpetual

from prefect.logging import get_logger
from prefect.server.concurrency.lease_storage import (
    ConcurrencyLeaseStorage,
    get_concurrency_lease_storage,
)
from prefect.server.database import PrefectDBInterface, provide_database_interface
from prefect.server.models.concurrency_limits_v2 import (
    bulk_decrement_active_slots,
    expire_deployment_concurrency_claim,
)
from prefect.server.services.perpetual_services import perpetual_service
from prefect.settings.context import get_current_settings

logger: logging.Logger = get_logger(__name__)


async def revoke_expired_lease(
    lease_id: Annotated[UUID, Logged],
    *,
    db: PrefectDBInterface = Depends(provide_database_interface),
    lease_storage: ConcurrencyLeaseStorage = Depends(get_concurrency_lease_storage),
) -> None:
    """Revoke a single expired lease (docket task)."""
    expired_lease = await lease_storage.read_lease(lease_id)
    released_claim = False
    async with db.session_context(
        begin_transaction=True, with_for_update=True
    ) as session:
        occupancy_seconds = (
            (datetime.now(UTC) - expired_lease.created_at).total_seconds()
            if expired_lease is not None
            else None
        )
        claim_result = await expire_deployment_concurrency_claim(
            session=session,
            lease_id=lease_id,
            occupancy_seconds=occupancy_seconds,
        )
        if claim_result is False:
            # A renewal won the race while this reaper waited for the claim lock.
            return
        if claim_result is True or claim_result == "released":
            released_claim = True
        elif expired_lease is None:
            await lease_storage.revoke_lease(lease_id)
            logger.warning(f"Lease {lease_id} should be revoked but was not found")
            return
        elif expired_lease.expiration > datetime.now(UTC):
            logger.info(
                f"Lease {lease_id} is no longer expired and will not be revoked; "
                f"it expires at {expired_lease.expiration.isoformat()}"
            )
            return
        elif expired_lease.metadata is None:
            logger.warning(f"Lease {lease_id} should be revoked but has no metadata")
            return
        elif expired_lease.metadata.deployment_claim:
            # Acquisition did not commit its SQL claim. The lease record is an
            # orphan and never had authoritative ownership of an active slot.
            logger.warning(
                f"Revoking unclaimed deployment lease {lease_id} without adjusting slots"
            )
        else:
            logger.info(
                f"Revoking lease {lease_id} for {len(expired_lease.resource_ids)} "
                f"concurrency limits with {expired_lease.metadata.slots} slots"
            )
            await bulk_decrement_active_slots(
                session=session,
                concurrency_limit_ids=expired_lease.resource_ids,
                slots=expired_lease.metadata.slots,
                occupancy_seconds=occupancy_seconds or 0,
            )

    if released_claim or expired_lease is not None:
        await lease_storage.revoke_lease(lease_id)


@perpetual_service(
    enabled_getter=lambda: get_current_settings().server.services.repossessor.enabled,
)
async def monitor_expired_leases(
    docket: Docket = CurrentDocket(),
    lease_storage: ConcurrencyLeaseStorage = Depends(get_concurrency_lease_storage),
    perpetual: Perpetual = Perpetual(
        automatic=True,
        every=timedelta(
            seconds=get_current_settings().server.services.repossessor.loop_seconds
        ),
    ),
) -> None:
    """Monitor for expired leases and schedule revocation tasks."""
    expired_lease_ids = await lease_storage.read_expired_lease_ids()

    if expired_lease_ids:
        logger.info(f"Scheduling revocation of {len(expired_lease_ids)} expired leases")

    for lease_id in expired_lease_ids:
        await docket.add(revoke_expired_lease, key=f"revoke-expired-lease:{lease_id}")(
            lease_id
        )
