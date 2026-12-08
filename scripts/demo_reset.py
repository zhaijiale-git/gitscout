"""演示前一键重置。

做三件事：
1. 备份并清空运行时数据（SQLite / 日报快照 / 画像）
2. 把日报时间设到 N 分钟后（默认 3 分钟）
3. 打印录制前检查清单

用法：
    .venv\\Scripts\\python.exe scripts\\demo_reset.py --minutes 3
    .venv\\Scripts\\python.exe scripts\\demo_reset.py --minutes 3 --reset-memory
    .venv\\Scripts\\python.exe scripts\\demo_reset.py --restore   # 恢复每天 09:00，不动数据
"""
from __future__ import annotations

import argparse
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ENV = ROOT / ".env"


def _set_push_time(hour: int, minute: int) -> None:
    text = ENV.read_text(encoding="utf-8")
    text, _ = re.subn(r"^PUSH_HOUR=.*$", f"PUSH_HOUR={hour}", text, flags=re.M)
    text, _ = re.subn(r"^PUSH_MINUTE=.*$", f"PUSH_MINUTE={minute}", text, flags=re.M)
    ENV.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--minutes", type=int, default=3, help="距离现在多少分钟后自动推送日报")
    parser.add_argument("--reset-memory", action="store_true", help="同时清空 data/memory/AGENTS.md")
    parser.add_argument("--restore", action="store_true", help="只恢复每天 09:00，不清数据")
    args = parser.parse_args()

    if not ENV.exists():
        print("找不到 .env，请在项目根目录运行")
        return 1

    if args.restore:
        _set_push_time(9, 0)
        print("已恢复日报时间为每天 09:00（数据未改动）")
        return 0

    now = datetime.now()
    target = now + timedelta(minutes=args.minutes)
    if target.date() != now.date():
        print("警告：目标时间跨天了，调度器会等到明天；建议换一个更早的时间")
        return 1

    DATA.mkdir(parents=True, exist_ok=True)
    backup = DATA / f"backup-{now:%Y%m%d-%H%M%S}"
    backup.mkdir(parents=True, exist_ok=True)

    moved: list[str] = []
    for name in (
        "gitscout.db",
        "checkpoints.db",
        "checkpoints.db-shm",
        "checkpoints.db-wal",
        "last_report.json",
        "profile.md",
    ):
        p = DATA / name
        if p.exists():
            shutil.copy2(p, backup / name)
            p.unlink()
            moved.append(name)

    if args.reset_memory:
        mem = DATA / "memory" / "AGENTS.md"
        if mem.exists():
            shutil.copy2(mem, backup / "AGENTS.md")
            mem.unlink()
            moved.append("memory/AGENTS.md")

    _set_push_time(target.hour, target.minute)

    print(f"备份目录：{backup}")
    print(f"已清空：{', '.join(moved) if moved else '（无运行时数据）'}")
    print(f"日报时间：{target:%H:%M}（约 {args.minutes} 分钟后）")
    print()
    print("接下来：")
    print("1. 确认没有其他 gitscout 进程在运行（单实例锁会拦住第二个）")
    print("2. 启动：.venv\\Scripts\\python.exe -m gitscout.main")
    print("3. 打开 http://localhost:8765 确认 feishu_connected=true")
    print("4. 删除飞书里和机器人的聊天记录")
    print("5. 开始录屏，等日报自动推送")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
