from __future__ import annotations
from typing import Any

from datetime import date

from app.models import SnapshotChanges

from app.models import SnapshotInfo

from app.models import ProjectFileResult


def detect_snapshot_changes(
    *,
    baseline_snapshot: dict[str, Any] | None,
    file_results: list[ProjectFileResult],
    report_date: date,
) -> tuple[SnapshotChanges, SnapshotInfo]:
    if baseline_snapshot is not None:
        raise ValueError("Only the registered observation is supported")
    return (
        SnapshotChanges(),
        SnapshotInfo(
            current_report_date=report_date.isoformat(),
            message="未找到历史基准快照，今日新增和状态变化暂无法判断。",
        ),
    )
