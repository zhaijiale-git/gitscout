from gitscout.scheduler import build_scheduler


async def test_registers_and_runs():
    n = {"v": 0}

    async def job():
        n["v"] += 1

    sched = build_scheduler(job, hour=9, minute=0)
    jobs = sched.get_jobs()
    assert len(jobs) == 1
    assert "hour='9'" in str(jobs[0].trigger)
    await jobs[0].func()
    assert n["v"] == 1
