import asyncio
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from docket import Docket
from sqlalchemy.ext.asyncio import AsyncSession

from prefect.server import models
from prefect.server.concurrency.lease_storage import ConcurrencyLimitLeaseMetadata
from prefect.server.concurrency.lease_storage.memory import (
    ConcurrencyLeaseStorage,
)
from prefect.server.database import orm_models
from prefect.server.database.dependencies import provide_database_interface
from prefect.server.models.concurrency_limits_v2 import (
    bulk_increment_active_slots,
    bulk_read_concurrency_limits,
    create_concurrency_limit,
)
from prefect.server.schemas.core import ConcurrencyLimitV2
from prefect.server.services.repossessor import (
    monitor_expired_leases,
    revoke_expired_lease,
)

pytestmark = pytest.mark.clear_db


class TestRevokeExpiredLease:
    @pytest.fixture
    def lease_storage(self):
        """Create a fresh concurrency lease storage for testing"""
        storage = ConcurrencyLeaseStorage()
        storage.leases.clear()
        storage.expirations.clear()
        return storage

    @pytest.fixture
    async def concurrency_limit(self, session: AsyncSession):
        """Create a concurrency limit in the database"""
        limit = await create_concurrency_limit(
            session=session,
            concurrency_limit=ConcurrencyLimitV2(
                name="test_limit",
                limit=10,
                avg_slot_occupancy_seconds=0.5,
            ),
        )
        await session.commit()
        return limit

    async def test_revoke_expired_lease(
        self, lease_storage, concurrency_limit, session: AsyncSession
    ):
        """Test revoking an expired lease successfully"""
        # Take a couple of slots
        await bulk_increment_active_slots(session, [concurrency_limit.id], 2)
        await session.commit()

        # Create a lease with metadata
        resource_ids = [concurrency_limit.id]
        metadata = ConcurrencyLimitLeaseMetadata(slots=2)
        lease = await lease_storage.create_lease(
            resource_ids=resource_ids,
            ttl=timedelta(seconds=-1),  # Already expired
            metadata=metadata,
        )

        # Verify initial state - lease should exist
        assert len(lease_storage.leases) == 1

        # Revoke the lease
        db = provide_database_interface()
        await revoke_expired_lease(
            lease.id,
            db=db,
            lease_storage=lease_storage,
        )

        # Verify the lease was processed and removed
        assert len(lease_storage.leases) == 0

        # Verify the slots were decremented
        concurrency_limit_name = concurrency_limit.name
        session.expire_all()
        limits = await bulk_read_concurrency_limits(session, [concurrency_limit_name])
        assert len(limits) == 1
        assert limits[0].active_slots == 0

    async def test_does_not_revoke_lease_renewed_after_expiry_scan(
        self, lease_storage, concurrency_limit, session: AsyncSession
    ):
        await bulk_increment_active_slots(session, [concurrency_limit.id], 1)
        await session.commit()

        lease = await lease_storage.create_lease(
            resource_ids=[concurrency_limit.id],
            ttl=timedelta(seconds=-1),
            metadata=ConcurrencyLimitLeaseMetadata(slots=1),
        )
        assert await lease_storage.read_expired_lease_ids() == [lease.id]

        renewed = await lease_storage.renew_lease(lease.id, timedelta(minutes=5))
        assert renewed is True

        await revoke_expired_lease(
            lease.id,
            db=provide_database_interface(),
            lease_storage=lease_storage,
        )

        lease_after_reap = await lease_storage.read_lease(lease.id)
        await session.refresh(concurrency_limit)
        assert lease_after_reap is not None
        assert concurrency_limit.active_slots == 1

    async def test_duplicate_reapers_preserve_replacement_capacity(
        self,
        lease_storage: ConcurrencyLeaseStorage,
        concurrency_limit: orm_models.ConcurrencyLimitV2,
        session: AsyncSession,
        monkeypatch: pytest.MonkeyPatch,
    ):
        await bulk_increment_active_slots(session, [concurrency_limit.id], 1)
        await session.commit()

        expired_lease = await lease_storage.create_lease(
            resource_ids=[concurrency_limit.id],
            ttl=timedelta(seconds=-1),
            metadata=ConcurrencyLimitLeaseMetadata(slots=1, deployment_claim=True),
        )
        await models.concurrency_limits_v2.create_deployment_concurrency_claim(
            session=session,
            lease_id=expired_lease.id,
            concurrency_limit_id=concurrency_limit.id,
            slots=1,
        )
        await session.commit()

        db = provide_database_interface()
        both_reapers_ready = asyncio.Event()
        allow_reapers_to_release = asyncio.Event()
        original_expire = (
            models.concurrency_limits_v2.expire_deployment_concurrency_claim
        )
        waiting_reapers = 0

        async def synchronized_expire(*args, **kwargs):
            nonlocal waiting_reapers
            waiting_reapers += 1
            if waiting_reapers == 2:
                both_reapers_ready.set()
            await allow_reapers_to_release.wait()
            return await original_expire(*args, **kwargs)

        # The service imported this function directly, so patch its reference.
        monkeypatch.setattr(
            "prefect.server.services.repossessor.expire_deployment_concurrency_claim",
            synchronized_expire,
        )
        reapers = [
            asyncio.create_task(
                revoke_expired_lease(
                    expired_lease.id, db=db, lease_storage=lease_storage
                )
            )
            for _ in range(2)
        ]
        try:
            await asyncio.wait_for(both_reapers_ready.wait(), timeout=5)
        finally:
            allow_reapers_to_release.set()
        await asyncio.gather(*reapers)

        replacement_acquired = await bulk_increment_active_slots(
            session, [concurrency_limit.id], 1
        )
        assert replacement_acquired
        await session.commit()
        replacement_lease = await lease_storage.create_lease(
            resource_ids=[concurrency_limit.id],
            ttl=timedelta(minutes=5),
            metadata=ConcurrencyLimitLeaseMetadata(slots=1, deployment_claim=True),
        )
        await models.concurrency_limits_v2.create_deployment_concurrency_claim(
            session=session,
            lease_id=replacement_lease.id,
            concurrency_limit_id=concurrency_limit.id,
            slots=1,
        )
        await session.commit()

        await revoke_expired_lease(
            expired_lease.id,
            db=db,
            lease_storage=lease_storage,
        )

        await session.refresh(concurrency_limit)
        assert concurrency_limit.active_slots == 1
        assert await lease_storage.read_lease(replacement_lease.id) is not None

    async def test_renewal_wins_against_queued_expiry_release(
        self,
        lease_storage: ConcurrencyLeaseStorage,
        concurrency_limit: orm_models.ConcurrencyLimitV2,
        session: AsyncSession,
        monkeypatch: pytest.MonkeyPatch,
    ):
        assert await bulk_increment_active_slots(session, [concurrency_limit.id], 1)
        lease = await lease_storage.create_lease(
            resource_ids=[concurrency_limit.id],
            ttl=timedelta(seconds=-1),
            metadata=ConcurrencyLimitLeaseMetadata(slots=1, deployment_claim=True),
        )
        await models.concurrency_limits_v2.create_deployment_concurrency_claim(
            session=session,
            lease_id=lease.id,
            concurrency_limit_id=concurrency_limit.id,
            slots=1,
        )
        await session.commit()

        reaper_waiting_for_limit_lock = asyncio.Event()
        resume_reaper_lock = asyncio.Event()
        original_lock_rows = models.concurrency_limits_v2._lock_concurrency_limit_rows

        async def pause_before_limit_lock(db, reaper_session, limit_ids):
            reaper_waiting_for_limit_lock.set()
            await resume_reaper_lock.wait()
            await original_lock_rows(db, reaper_session, limit_ids)

        monkeypatch.setattr(
            models.concurrency_limits_v2,
            "_lock_concurrency_limit_rows",
            pause_before_limit_lock,
        )
        db = provide_database_interface()

        reaper_task = asyncio.create_task(
            revoke_expired_lease(lease.id, db=db, lease_storage=lease_storage)
        )
        try:
            await asyncio.wait_for(reaper_waiting_for_limit_lock.wait(), timeout=5)
            # Renewal happens while the reaper has captured the expired lease
            # and is paused at its SQL lock acquisition boundary.
            assert await lease_storage.renew_lease(lease.id, timedelta(minutes=5))
        finally:
            resume_reaper_lock.set()

        await asyncio.wait_for(reaper_task, timeout=5)
        current_lease = await lease_storage.read_lease(lease.id)
        await session.refresh(concurrency_limit)
        assert current_lease is not None
        assert concurrency_limit.active_slots == 1

    async def test_reaper_waits_for_uncommitted_claim_insert(
        self,
        lease_storage: ConcurrencyLeaseStorage,
        concurrency_limit: orm_models.ConcurrencyLimitV2,
        session: AsyncSession,
    ):
        """The limit row lock serializes reaping with acquisition on PostgreSQL."""
        await session.commit()
        db = provide_database_interface()
        lease_created = asyncio.Event()
        allow_claim_insert = asyncio.Event()

        async def acquire_and_insert_claim() -> UUID:
            async with db.session_context(
                begin_transaction=True, with_for_update=True
            ) as acquisition_session:
                assert await bulk_increment_active_slots(
                    acquisition_session, [concurrency_limit.id], 1
                )
                lease = await lease_storage.create_lease(
                    [concurrency_limit.id],
                    timedelta(seconds=-1),
                    ConcurrencyLimitLeaseMetadata(slots=1, deployment_claim=True),
                )
                lease_created.set()
                await allow_claim_insert.wait()
                await models.concurrency_limits_v2.create_deployment_concurrency_claim(
                    session=acquisition_session,
                    lease_id=lease.id,
                    concurrency_limit_id=concurrency_limit.id,
                    slots=1,
                )
                return lease.id

        acquisition = asyncio.create_task(acquire_and_insert_claim())
        await asyncio.wait_for(lease_created.wait(), timeout=5)
        # Starting the reaper while the slot update is uncommitted exercises the
        # exact interval in which PostgreSQL cannot see the claim row yet.
        reaper_started = asyncio.Event()
        original_read = lease_storage.read_lease

        async def signal_reaper_read(lease_id):
            current = await original_read(lease_id)
            reaper_started.set()
            return current

        # Signal only the reaper's first external read; acquisition has already
        # finished its lease creation by this point.
        lease_storage.read_lease = signal_reaper_read
        try:
            lease = await original_read(next(iter(lease_storage.leases)))
            assert lease is not None
            reaper = asyncio.create_task(
                revoke_expired_lease(lease.id, db=db, lease_storage=lease_storage)
            )
            await asyncio.wait_for(reaper_started.wait(), timeout=5)
            allow_claim_insert.set()
            lease_id = await asyncio.wait_for(acquisition, timeout=5)
            await asyncio.wait_for(reaper, timeout=5)
        finally:
            allow_claim_insert.set()
            lease_storage.read_lease = original_read

        await session.refresh(concurrency_limit)
        assert concurrency_limit.active_slots == 0
        assert await lease_storage.read_lease(lease_id) is None

    async def test_revoke_expired_lease_missing_lease(
        self, lease_storage, concurrency_limit
    ):
        """Test handling of missing lease (lease returns None)"""
        # Create a lease but manually remove it to simulate missing lease
        resource_ids = [concurrency_limit.id]
        metadata = ConcurrencyLimitLeaseMetadata(slots=1)
        lease = await lease_storage.create_lease(
            resource_ids=resource_ids,
            ttl=timedelta(seconds=-1),  # Already expired
            metadata=metadata,
        )

        # Manually remove the lease to simulate it being missing
        lease_storage.leases.clear()

        # Revoke the lease - should handle gracefully
        db = provide_database_interface()
        await revoke_expired_lease(
            lease.id,
            db=db,
            lease_storage=lease_storage,
        )

        # Verify no error was raised and no leases remain
        assert len(lease_storage.leases) == 0
        # The stale expiration entry is cleared so the lease isn't reported as
        # expired forever
        assert lease_storage.expirations == {}

    async def test_revoke_expired_lease_skips_renewed_lease(
        self, lease_storage, session: AsyncSession
    ):
        """A lease that is no longer expired must keep its slots and its file"""
        # A limit without decay so active_slots only changes on revocation
        limit = await create_concurrency_limit(
            session=session,
            concurrency_limit=ConcurrencyLimitV2(
                name="test_limit_without_decay",
                limit=10,
                slot_decay_per_second=0.0,
                avg_slot_occupancy_seconds=2.0,
            ),
        )
        await session.commit()
        limit_id, limit_name = limit.id, limit.name

        await bulk_increment_active_slots(session, [limit_id], 2)
        await session.commit()

        lease = await lease_storage.create_lease(
            resource_ids=[limit_id],
            ttl=timedelta(minutes=5),  # Not expired
            metadata=ConcurrencyLimitLeaseMetadata(slots=2),
        )

        db = provide_database_interface()
        await revoke_expired_lease(
            lease.id,
            db=db,
            lease_storage=lease_storage,
        )

        assert await lease_storage.read_lease(lease.id) is not None

        session.expire_all()
        limits = await bulk_read_concurrency_limits(session, [limit_name])
        assert limits[0].active_slots == 2

    async def test_revoke_expired_lease_missing_metadata(
        self, lease_storage, concurrency_limit
    ):
        """Test handling of lease with missing metadata"""
        # Create a lease without metadata
        resource_ids = [concurrency_limit.id]
        lease = await lease_storage.create_lease(
            resource_ids=resource_ids,
            ttl=timedelta(seconds=-1),  # Already expired
            metadata=None,  # No metadata
        )

        # Verify initial state - lease should exist
        assert len(lease_storage.leases) == 1

        # Revoke the lease - should handle gracefully and not revoke
        db = provide_database_interface()
        await revoke_expired_lease(
            lease.id,
            db=db,
            lease_storage=lease_storage,
        )

        # Verify lease was not processed due to missing metadata
        assert len(lease_storage.leases) == 1  # Lease should still exist


class TestMonitorExpiredLeases:
    @pytest.fixture
    def lease_storage(self):
        """Create a fresh concurrency lease storage for testing"""
        storage = ConcurrencyLeaseStorage()
        storage.leases.clear()
        storage.expirations.clear()
        return storage

    @pytest.fixture
    async def concurrency_limit(self, session: AsyncSession):
        """Create a concurrency limit in the database"""
        limit = await create_concurrency_limit(
            session=session,
            concurrency_limit=ConcurrencyLimitV2(
                name="test_limit",
                limit=10,
                avg_slot_occupancy_seconds=0.5,
            ),
        )
        await session.commit()
        return limit

    async def test_monitor_finds_expired_leases(self, lease_storage, concurrency_limit):
        """Test that monitor_expired_leases finds expired leases"""
        # Create an expired lease
        resource_ids = [concurrency_limit.id]
        metadata = ConcurrencyLimitLeaseMetadata(slots=2)
        await lease_storage.create_lease(
            resource_ids=resource_ids,
            ttl=timedelta(seconds=-1),  # Already expired
            metadata=metadata,
        )

        # Verify initial state
        assert len(lease_storage.leases) == 1

        # Use a real Docket instance with unique name for isolation
        async with Docket(name=f"test-{uuid4()}", url="memory://") as docket:
            docket.register(revoke_expired_lease)

            await monitor_expired_leases(
                docket=docket,
                lease_storage=lease_storage,
            )

            # Verify a task was scheduled via snapshot
            snapshot = await docket.snapshot()
            assert snapshot.total_tasks == 1

    async def test_monitor_ignores_non_expired_leases(
        self, lease_storage, concurrency_limit
    ):
        """Test that monitor_expired_leases ignores non-expired leases"""
        # Create a non-expired lease
        resource_ids = [concurrency_limit.id]
        metadata = ConcurrencyLimitLeaseMetadata(slots=2)
        await lease_storage.create_lease(
            resource_ids=resource_ids,
            ttl=timedelta(minutes=5),  # Not expired
            metadata=metadata,
        )

        # Verify initial state
        assert len(lease_storage.leases) == 1

        # Use a real Docket instance with unique name for isolation
        async with Docket(name=f"test-{uuid4()}", url="memory://") as docket:
            docket.register(revoke_expired_lease)

            await monitor_expired_leases(
                docket=docket,
                lease_storage=lease_storage,
            )

            # Verify no tasks were scheduled
            snapshot = await docket.snapshot()
            assert snapshot.total_tasks == 0

    async def test_monitor_schedules_multiple_tasks(
        self, lease_storage, session: AsyncSession
    ):
        """Test that monitor schedules tasks for multiple expired leases"""
        # Create multiple concurrency limits
        limits = []
        for i in range(3):
            limit = await create_concurrency_limit(
                session=session,
                concurrency_limit=ConcurrencyLimitV2(
                    name=f"test_limit_{i}",
                    limit=10,
                    slot_decay_per_second=0.0,
                    avg_slot_occupancy_seconds=2.0,
                ),
            )
            limits.append(limit)

        await session.commit()

        # Create multiple expired leases
        for i, limit in enumerate(limits):
            slots = i + 1
            metadata = ConcurrencyLimitLeaseMetadata(slots=slots)
            await lease_storage.create_lease(
                resource_ids=[limit.id],
                ttl=timedelta(seconds=-1),  # Already expired
                metadata=metadata,
            )

        # Verify initial state
        assert len(lease_storage.leases) == 3

        # Use a real Docket instance with unique name for isolation
        async with Docket(name=f"test-{uuid4()}", url="memory://") as docket:
            docket.register(revoke_expired_lease)

            await monitor_expired_leases(
                docket=docket,
                lease_storage=lease_storage,
            )

            # Verify all tasks were scheduled
            snapshot = await docket.snapshot()
            assert snapshot.total_tasks == 3

    async def test_monitor_does_not_enqueue_a_lease_twice(
        self, lease_storage, concurrency_limit
    ):
        """A second pass before the first task runs must not enqueue a duplicate"""
        await lease_storage.create_lease(
            resource_ids=[concurrency_limit.id],
            ttl=timedelta(seconds=-1),  # Already expired
            metadata=ConcurrencyLimitLeaseMetadata(slots=2),
        )

        async with Docket(name=f"test-{uuid4()}", url="memory://") as docket:
            docket.register(revoke_expired_lease)

            await monitor_expired_leases(docket=docket, lease_storage=lease_storage)
            await monitor_expired_leases(docket=docket, lease_storage=lease_storage)

            snapshot = await docket.snapshot()
            assert snapshot.total_tasks == 1
