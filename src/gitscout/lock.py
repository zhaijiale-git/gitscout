from __future__ import annotations

import sys
from pathlib import Path
from typing import IO


def acquire_instance_lock(data_dir: Path) -> IO[str]:
    """获取进程级单实例锁。

    飞书长连接是集群推送：同一个应用如果起了多个进程，每条事件只会随机推给
    其中一条连接，表现为「有时收得到、有时收不到」。这里用文件锁保证同一时间
    只有一个 gitscout 进程能连飞书。

    返回的文件对象需要保持存活（进程退出时由操作系统释放锁）。
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    lock_path = data_dir / "gitscout.lock"
    lock_file = open(lock_path, "a+", encoding="utf-8")
    try:
        lock_file.seek(0)
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        lock_file.close()
        raise RuntimeError(
            "另一个 gitscout 实例正在运行（data/gitscout.lock 被占用）。"
            "请先停掉旧进程再启动，否则飞书事件会被随机分到不同连接。"
        ) from exc
    lock_file.seek(0, 2)
    lock_file.write(f"{__import__('os').getpid()}\n")
    lock_file.flush()
    return lock_file
