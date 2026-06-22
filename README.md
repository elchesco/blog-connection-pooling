# Code companion — the 87-connection tightrope

```
00-pool-config/      the async engine + the sizing math in one comment
01-the-collision/    why in-process workers share the web pool; the outage
02-mitigations/      pre_ping, recycle, and the NullPool test engine
03-connection-budget/ a tiny calculator for "how many tasks fit under the cap"
04-rds-proxy/        the proxy config + the asyncpg pinning trap + CDK sketch
```

## Reading order

1. `00` → `02` — how the pool is built and kept healthy.
2. `03` — the math that turns `max_connections` into a max task count.
3. `04` — the escape hatch, and the asyncpg config that makes it actually work.

## The one number everything depends on

```sql
SHOW max_connections;                 -- e.g. 87 on a small instance...
SELECT count(*) FROM pg_stat_activity; -- ...minus what's already in use
```

Every pooling decision is downstream of `max_connections` minus the reserved
superuser slots. Find it before you tune anything.

## Pinned facts used in the post

| Thing | Value |
| --- | --- |
| Driver | `postgresql+asyncpg` |
| Pool (per process) | `pool_size=8`, `max_overflow=12` |
| `pool_pre_ping` / `pool_recycle` | `True` / `1800` s |
| RDS instance | `db.t3.micro`, `max_connections` ≈ 87 after reserved |
| RDS Proxy price | ≈ `$0.015 / vCPU-hr` (≈ $21/mo on 2-vCPU) |
| Pin metric to watch | `DatabaseConnectionsCurrentlySessionPinned` |

> RDS pricing and `max_connections` defaults drift with instance class and
> parameter group — verify before quoting.
