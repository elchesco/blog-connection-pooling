"""Turn max_connections into a max-task-count. Run it before you pick pool_size
or set an autoscaling maxCapacity.

    python budget.py
"""


def per_task(pool_size: int, max_overflow: int, uvicorn_workers: int) -> int:
    return (pool_size + max_overflow) * uvicorn_workers


def fits(
    *,
    max_connections: int,
    reserved: int,          # rds_superuser_reserved_connections + your own slack
    other_services: int,    # e.g. a second service's pool against the same DB
    pool_size: int,
    max_overflow: int,
    uvicorn_workers: int,
    deploy_overlap: int = 2,  # old task draining while new task starts
) -> dict:
    budget = max_connections - reserved - other_services
    task = per_task(pool_size, max_overflow, uvicorn_workers)
    # During a rolling deploy, deploy_overlap tasks exist at once.
    max_tasks_steady = budget // task
    max_tasks_safe = budget // (task * deploy_overlap)
    return {
        "usable_budget": budget,
        "conns_per_task": task,
        "max_tasks_steady_state": max_tasks_steady,
        "max_tasks_with_deploy_overlap": max_tasks_safe,
    }


if __name__ == "__main__":
    # The real numbers from the post: t3.micro, 8/12 pool, 2 uvicorn workers,
    # a second service taking 10, ~3 reserved.
    print(
        fits(
            max_connections=90,
            reserved=3,
            other_services=10,
            pool_size=8,
            max_overflow=12,
            uvicorn_workers=2,
        )
    )
    # -> {'usable_budget': 77, 'conns_per_task': 40,
    #     'max_tasks_steady_state': 1, 'max_tasks_with_deploy_overlap': 0}
    #
    # One task fits at steady state. But a rolling deploy briefly needs a 2nd
    # task's 40 conns (80 > 77) — so there's ZERO deploy-time margin; it only
    # works because the overlap window is short and the second service rarely
    # peaks at the same instant. That 0 IS the "~0 headroom" the post describes,
    # and it's why CPU autoscaling can't add a real 2nd task without a bigger DB
    # or a proxy. (See 04-rds-proxy.)
