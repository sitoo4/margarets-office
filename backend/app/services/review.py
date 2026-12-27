from __future__ import annotations

from typing import Any

from app.models import BatchInspectResult

from app.models import ReportItem

from app.services.draft import build_standard_daily_report_draft

from app.services.draft import stable_suffix


class WorkflowService:
    @staticmethod
    def prepare_daily_review(
        inspection_result: BatchInspectResult, hits, report_id: str
    ):
        report_items = [
            report_item_from_follow_up(report_id, index, item.model_dump(mode="json"))
            for index, item in enumerate(hits, start=1)
        ]
        return (
            report_items,
            build_standard_daily_report_draft(inspection_result, report_items),
        )


def report_item_from_follow_up(
    report_id: str, index: int, item: dict[str, Any]
) -> ReportItem:
    title = item.get("title") or item.get("demand_name") or f"未命名事项 {index}"
    record_id = item.get("recordId") or ""
    return ReportItem(
        id=f"ri-{stable_suffix(report_id, str(index), title, record_id)}",
        report_id=report_id,
        source_follow_up_id=item.get("id") or "",
        title=title,
        owner=item.get("owner") or "PMO",
        rawStatus=item.get("rawStatus") or "",
        current_status=item.get("current_status") or item.get("rawStatus") or "",
        rule_id=item.get("rule_id") or "",
        rule_label=item.get("rule_label") or "",
        risk_level=item.get("risk_level") or "",
        suggested_confirmation=item.get("suggested_confirmation") or "",
        daily_report_phrase=item.get("daily_report_phrase") or "",
        source_project=item.get("source_project") or "",
        source_project_name=item.get("source_project_name")
        or item.get("project_name")
        or "",
        source_file=item.get("source_file") or item.get("file_name") or "",
        source_row=item.get("source_row") or 0,
        recordId=record_id,
    )
