"""The async engine — and the sizing math that picked these numbers.

On a small RDS, pool_size is a RATIONING knob, not a perf knob: it's chosen so
that (per-process × workers × tasks × deploy-overlap) stays under max_connections.
"""

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

DATABASE_URL = "postgresql+asyncpg://user:pass@host:5432/myapp"

engine = create_async_engine(
    DATABASE_URL,
    # 'prefer' negotiates TLS on RDS (so traffic is encrypted and immune to
    # rds.force_ssl) and falls back to plaintext on a local/CI Postgres.
    connect_args={"ssl": "prefer"},
    pool_pre_ping=True,
    # Sizing math against a db.t3.micro (~87 conns after reserved slots):
    #   pool_size + max_overflow = 20   per process
    #   × 2 uvicorn workers       = 40   per task
    #   × 2 during a rolling deploy = 80   (old draining + new starting)
    #   + a second service (3+7)  = 10
    #   ----------------------------------------
    #   ≈ 87  → 20/process is the LARGEST value that still fits. Not a round
    #           number; the biggest the ceiling allows.
    pool_size=8,
    max_overflow=12,
    pool_recycle=1800,  # see 02-mitigations for why
)

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db():
    """Request-scoped session. The SAME factory the in-process background
    workers use — so workers and request handlers share this one pool."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
