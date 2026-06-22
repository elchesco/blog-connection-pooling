"""Keeping held connections healthy, and pooling correctly under pytest.

These don't keep you under the cap (that's sizing) — they keep the connections
you DO hold from going stale, leaking, or breaking across test event loops.
"""

from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

# ── Production: pre_ping + recycle (already on the engine in 00) ──────────────
#
# pool_pre_ping=True
#   A cheap `SELECT 1` before each checkout; if the socket is dead (RDS reboot,
#   NAT/firewall idle timeout on a long-lived worker or WebSocket), SQLAlchemy
#   reconnects transparently instead of throwing on first use.
#
# pool_recycle=1800
#   The backstop pre_ping can't give you: some dead connections still answer
#   `SELECT 1` until you really use them, so we cap connection age outright.


# ── Tests: NO pool ───────────────────────────────────────────────────────────
# pytest-asyncio spins a fresh event loop per test; pooled asyncpg connections
# don't survive being reused across loops ("attached to a different loop").
# NullPool opens+closes a connection per checkout — correct, if slower, for tests.
TEST_DATABASE_URL = "postgresql+asyncpg://user:pass@localhost:5432/myapp_test"

test_engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
TestSessionLocal = async_sessionmaker(test_engine, expire_on_commit=False)
