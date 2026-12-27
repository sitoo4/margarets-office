from __future__ import annotations

from collections import Counter

from typing import Any

from app.models import BatchInspectResult

from app.models import ReportItem


def build_standard_daily_report_draft(
    inspection_result: BatchInspectResult, report_items: list[ReportItem]
) -> str:
    summary = inspection_result.batch_summary
    sections: list[str] = [
        f"{inspection_result.project_name} 日报告（{inspection_result.report_date}）",
        build_daily_summary_line(inspection_result),
    ]
    body_sections = build_daily_body_sections(inspection_result)
    sections.extend(body_sections or ["今日暂无需要同步到群里的事项。"])
    return "\n\n".join((section for section in sections if section)).strip()


def build_daily_summary_line(inspection_result: BatchInspectResult) -> str:
    summary = inspection_result.batch_summary
    detail_parts = []
    if summary.get("waiting_release_acceptance_count", 0):
        detail_parts.append(
            f"待发布验收 {summary.get('waiting_release_acceptance_count', 0)} 个"
        )
    if summary.get("pending_settlement_count", 0):
        detail_parts.append(f"待结款 {summary.get('pending_settlement_count', 0)} 个")
    line = f"今日解析 {summary.get('file_count', 0)} 个文件，共 {summary.get('total_rows', 0)} 条需求，跟进项 {summary.get('follow_up_count', 0)} 个"
    if detail_parts:
        line += f"（{'、'.join(detail_parts)}）"
    if summary.get("data_quality_warning_count", 0):
        line += f"，数据质量警告 {summary.get('data_quality_warning_count', 0)} 条"
    return line + "。"


def build_daily_body_sections(inspection_result: BatchInspectResult) -> list[str]:
    items = list(inspection_result.merged_follow_up_items)
    sections: list[str] = []
    used_item_ids: set[str] = set()
    today_new_lines = today_new_report_lines(inspection_result)
    if today_new_lines:
        sections.append("\n".join(["今日新增需求", *today_new_lines]))
    status_change_lines = status_change_report_lines(inspection_result)
    if status_change_lines:
        sections.append("\n".join(["今日状态变化", *status_change_lines]))
    completed_change_lines = completed_change_report_lines(inspection_result)
    if completed_change_lines:
        sections.append("\n".join(["今日完成 / 今日验收通过", *completed_change_lines]))
    evaluation_items = [
        item
        for item in items
        if is_pending_evaluation_missing_effort(item)
        or is_pending_evaluation_status_update(item)
    ]
    if evaluation_items:
        used_item_ids.update((item.id for item in evaluation_items))
        sections.append(
            "\n".join(["今日评估跟进", *daily_phrase_lines(evaluation_items)])
        )
    document_record_missing = [
        item for item in items if is_document_record_missing(item)
    ]
    if document_record_missing:
        used_item_ids.update((item.id for item in document_record_missing))
        sections.append(
            "\n".join(["资料录入待确认", *daily_phrase_lines(document_record_missing)])
        )
    completed_items = [
        item
        for item in items
        if item.id not in used_item_ids and is_today_completed_item(item)
    ]
    if completed_items:
        used_item_ids.update((item.id for item in completed_items))
        sections.append("\n".join(["今日完成", *daily_phrase_lines(completed_items)]))
    progress_items = [
        item
        for item in items
        if item.id not in used_item_ids and is_in_progress_report_item(item)
    ]
    if progress_items:
        used_item_ids.update((item.id for item in progress_items))
        sections.append(
            "\n".join(["正在推进中的", *daily_phrase_lines(progress_items)])
        )
    remaining_items = [item for item in items if item.id not in used_item_ids]
    if remaining_items:
        sections.append("\n".join(["其他跟进项", *daily_phrase_lines(remaining_items)]))
    summary_candidates = summary_only_report_candidates(inspection_result)
    if summary_candidates:
        sections.append("\n".join(["巡检摘要", *summary_candidates]))
    return sections


def summary_only_report_candidates(inspection_result: BatchInspectResult) -> list[str]:
    phrase_counts = Counter(
        (
            item.daily_report_phrase
            for item in inspection_result.merged_follow_up_items
            if item.daily_report_phrase
        )
    )
    summary_candidates: list[str] = []
    for candidate in inspection_result.merged_report_candidates:
        if not candidate:
            continue
        if phrase_counts[candidate] > 0:
            phrase_counts[candidate] -= 1
        else:
            summary_candidates.append(candidate)
    return summary_candidates


def daily_phrase_lines(items) -> list[str]:
    return [item.daily_report_phrase or fallback_item_phrase(item) for item in items]


def fallback_item_phrase(item) -> str:
    owner = owner_label(getattr(item, "owner", ""))
    title = quote_demand_title(
        getattr(item, "title", "") or getattr(item, "demand_name", "")
    )
    action = (
        getattr(item, "suggested_action", "")
        or getattr(item, "suggested_confirmation", "")
        or "请同步当前进展。"
    )
    prefix = owner_mention(owner)
    return f"{prefix} {title} {action}"


def today_new_report_lines(inspection_result: BatchInspectResult) -> list[str]:
    allowed_items = [
        item
        for item in inspection_result.snapshot_changes.new_items
        if is_today_new_allowed(item)
    ]
    groups: dict[str, list[Any]] = {}
    for item in allowed_items:
        owner = owner_label(
            item.owner or ("PMO" if item.project_type == "requirement" else "")
        )
        groups.setdefault(owner, []).append(item)
    lines = []
    for owner, group in groups.items():
        titles = "".join((quote_demand_title(item.title) for item in group))
        statuses = sorted(
            {
                item.current_status or item.rawStatus
                for item in group
                if item.current_status or item.rawStatus
            }
        )
        status_text = (
            f"当前状态为「{statuses[0]}」"
            if len(statuses) == 1
            else "当前状态需分别确认"
        )
        prefix = owner_mention(owner)
        lines.append(f"{prefix} {titles}{status_text}，请及时确认～")
    return lines


def status_change_report_lines(inspection_result: BatchInspectResult) -> list[str]:
    lines = []
    for item in inspection_result.snapshot_changes.status_changes:
        owner = owner_label(item.owner)
        prefix = owner_mention(owner)
        old_status = item.old_status or "未记录"
        new_status = item.new_status or item.current_status or "待确认"
        lines.append(
            f"{prefix}：{quote_demand_title(item.title)}{old_status} -> {new_status}"
        )
    return lines


def completed_change_report_lines(inspection_result: BatchInspectResult) -> list[str]:
    groups: dict[str, list[Any]] = {}
    for item in inspection_result.snapshot_changes.completed_today:
        owner = owner_label(
            item.owner or ("PMO" if item.project_type == "requirement" else "")
        )
        groups.setdefault(owner, []).append(item)
    lines = []
    for owner, group in groups.items():
        titles = "".join((quote_demand_title(item.title) for item in group))
        prefix = owner_mention(owner)
        lines.append(f"{prefix}：{titles} 今日完成 / 验收通过。")
    return lines


def quote_demand_title(title: str) -> str:
    cleaned = str(title or "").strip()
    if not cleaned:
        return "「未命名需求」"
    if cleaned.startswith("「") and cleaned.endswith("」"):
        return cleaned
    return f"「{cleaned}」"


def owner_label(owner: str) -> str:
    cleaned = str(owner or "").strip()
    if not cleaned or cleaned in {"PMO", "pmo"}:
        return "PMO"
    return cleaned


def owner_mention(owner: str) -> str:
    cleaned = owner_label(owner)
    if cleaned == "PMO" or cleaned.startswith("@"):
        return cleaned
    return f"@{cleaned}"


def has_text_match(values: list[str], keywords: list[str]) -> bool:
    return any((keyword in value for value in values for keyword in keywords))


def item_values(item) -> list[str]:
    return [
        str(value)
        for value in [
            getattr(item, "current_status", ""),
            getattr(item, "rawStatus", ""),
            getattr(item, "rule_id", ""),
            getattr(item, "rule_label", ""),
            *(getattr(item, "tags", []) or []),
        ]
        if value
    ]


def is_pending_evaluation_missing_effort(item) -> bool:
    return getattr(item, "rule_id", "") == "REQUIREMENT_EVALUATION_EFFORT_MISSING"


def is_pending_evaluation_status_update(item) -> bool:
    return getattr(item, "rule_id", "") == "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED"


def is_document_record_missing(item) -> bool:
    return getattr(item, "rule_id", "") == "PMO_DOCUMENT_RECORD_MISSING"


def is_today_completed_item(item) -> bool:
    return has_text_match(
        item_values(item),
        ["今日完成", "已完成", "已关闭", "已完结", "验收通过", "COMPLETED"],
    )


def is_in_progress_report_item(item) -> bool:
    return has_text_match(
        item_values(item),
        ["开发中", "测试中", "测试阶段", "待发版", "待验收", "发版", "验收", "测试"],
    )


def is_today_new_allowed(item) -> bool:
    text = " ".join((value for value in [item.current_status, item.rawStatus] if value))
    if has_text_match(
        [text],
        [
            "待结款",
            "验收完待结款",
            "已完结",
            "挂起",
            "暂停",
            "已关闭",
            "已取消",
            "无需处理",
            "暂不处理",
        ],
    ):
        return False
    return has_text_match(
        [text],
        [
            "待评估",
            "已评估待确认",
            "待开发",
            "开发中",
            "测试中",
            "测试阶段",
            "待发版",
            "待验收",
        ],
    )


def stable_suffix(*parts: str) -> str:
    import hashlib

    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:12]
