"""RDS Proxy removes the connection wall — IF you stop asyncpg from pinning.

The proxy multiplexes many client connections onto few backend ones, so task
count stops being capped by max_connections. But it can only multiplex a "clean"
session; the moment a session caches a prepared statement, runs SET, takes a
session-level advisory lock, or makes a temp table, the proxy PINS that client
to one backend connection and stops multiplexing it.

asyncpg caches prepared statements for every query BY DEFAULT, so out of the box
on RDS Proxy it pins almost everything and the proxy becomes a (slower)
pass-through. Disable the cache and audit your locks.
"""

from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine

DATABASE_URL = "postgresql+asyncpg://user:pass@my-proxy.proxy-xxxx.us-east-1.rds.amazonaws.com:5432/myapp"

engine = create_async_engine(
    DATABASE_URL,
    connect_args={
        "ssl": "require",              # RDS Proxy requires TLS
        "statement_cache_size": 0,         # <-- the key: no prepared-statement cache
        "prepared_statement_cache_size": 0,
    },
    # Let the PROXY own the pool. App-side pooling on top of proxy pooling is
    # double-pooling; NullPool (or a tiny pool) hands rationing to the proxy.
    poolclass=NullPool,
)

# Other pinning triggers to hunt down before declaring victory:
#   - session-level `SET ...`            -> scope to `SET LOCAL` (per-transaction)
#   - pg_advisory_lock(...)              -> use pg_advisory_xact_lock(...) so the
#                                           pin releases at COMMIT, not at disconnect
#   - temp tables / LISTEN / WITH HOLD cursors
#
# Verify it actually multiplexes with the CloudWatch metric:
#   DatabaseConnectionsCurrentlySessionPinned  → should stay near zero.


# ── CDK sketch (for reference; not runnable here) ────────────────────────────
#
# const proxy = new rds.DatabaseProxy(this, "Proxy", {
#   proxyTarget: rds.ProxyTarget.fromInstance(dbInstance),
#   secrets: [dbInstance.secret!],
#   vpc,
#   requireTLS: true,
#   idleClientTimeout: cdk.Duration.minutes(30),
#   maxConnectionsPercent: 90,   // cap of the DB's max_connections the proxy uses
# });
# // App connects to proxy.endpoint instead of dbInstance.dbInstanceEndpointAddress.
# // Cost: ~$0.015 / vCPU-hr of the instance — NOT free tier.
