from __future__ import annotations

from collections import Counter

from typing import Any

import pandas as pd

from app.models import BatchInspectResult

from app.models import DataQualityReport

from app.models import ProjectFileResult

from app.services.profiles import ProjectProfile

from app.services.report_engine import RULE_PRIORITY

from app.services.report_engine import run_rules

from app.services.work_item_mapper import map_dataframe_to_work_items


def build_file_summary(items, follow_up, snapshot_changes) -> dict[str, Any]:
    return {
        "total_rows": len(items),
        "follow_up_count": len(follow_up),
        "status_change_count": sum(
            (
                1
                for change in snapshot_changes
                if "status_changed" in change.change_types
            )
        ),
        "new_record_count": sum(
            (1 for change in snapshot_changes if "new_record" in change.change_types)
        ),
        "today_new_count": 0,
        "high_risk_count": sum((1 for item in follow_up if item.risk_level == "高")),
        "medium_risk_count": sum((1 for item in follow_up if item.risk_level == "中")),
        "low_risk_count": sum((1 for item in follow_up if item.risk_level == "低")),
    }


def build_batch_summary(file_results: list[ProjectFileResult]) -> dict[str, Any]:
    follow_up_items = [
        item for result in file_results for item in result.follow_up_items
    ]
    work_items = [item for result in file_results for item in result.work_items]
    parsed_results = [
        result for result in file_results if result.project_type != "failed"
    ]
    failed_results = [
        result for result in file_results if result.project_type == "failed"
    ]
    return {
        "file_count": len(file_results),
        "parsed_file_count": len(parsed_results),
        "failed_file_count": len(failed_results),
        "total_rows": sum((result.summary["total_rows"] for result in file_results)),
        "follow_up_count": len(follow_up_items),
        "status_change_count": sum(
            (result.summary.get("status_change_count", 0) for result in file_results)
        ),
        "today_new_count": sum(
            (len(result.today_new_items) for result in file_results)
        ),
        "near_ddl_count": sum(
            (
                1
                for item in follow_up_items
                if "DDL" in item.tags or "临近DDL" in item.tags
            )
        ),
        "waiting_release_acceptance_count": sum(
            (
                1
                for item in follow_up_items
                if "待发版" in item.tags or "待验收" in item.tags
            )
        ),
        "pending_settlement_count": sum(
            (
                1
                for item in work_items
                if item.settlementStatus in {"未结算", "已同步待结算"}
                or item.normalizedStatus == "已同步待结算"
            )
        ),
        "data_quality_warning_count": sum(
            (count_quality_warnings(result.data_quality) for result in file_results)
        ),
    }


def count_quality_warnings(quality: DataQualityReport) -> int:
    return (
        len(quality.missing_core_fields)
        + len(quality.unmapped_columns)
        + len(quality.duplicate_standard_fields)
        + len(quality.rule_warnings)
    )


def merge_quality(qualities: list[DataQualityReport]) -> DataQualityReport:
    return DataQualityReport(
        missing_core_fields=sorted(
            {field for quality in qualities for field in quality.missing_core_fields}
        ),
        unmapped_columns=sorted(
            {field for quality in qualities for field in quality.unmapped_columns}
        ),
        ignored_columns=sorted(
            {field for quality in qualities for field in quality.ignored_columns}
        ),
        duplicate_standard_fields=sorted(
            {
                field
                for quality in qualities
                for field in quality.duplicate_standard_fields
            }
        ),
        empty_core_fields={},
        rule_warnings=[
            warning for quality in qualities for warning in quality.rule_warnings
        ],
    )


def quality_to_field_mapping(
    df: pd.DataFrame, profile: ProjectProfile
) -> dict[str, str]:
    lookup = {
        normalize_header(alias): target
        for target, aliases in profile.field_mapping.items()
        for alias in aliases
    }
    return {
        str(column).strip(): lookup[normalize_header(str(column).strip())]
        for column in df.columns
        if lookup.get(normalize_header(str(column).strip()))
    }


def normalize_header(value: object) -> str:
    return str(value).strip().replace("\n", "").replace(" ", "")


def sort_follow_up_items(items) -> list:
    risk_rank = {"高": 3, "中": 2, "低": 1}
    return sorted(
        items,
        key=lambda item: (
            -RULE_PRIORITY.get(item.rule_id, 0),
            -risk_rank.get(item.risk_level, 0),
            item.source_project_name,
            item.source_file,
            item.source_row,
            item.demand_name,
        ),
    )


def sort_follow_up_candidates(sorted_items, candidates: list[str]) -> list[str]:
    follow_up_phrase_counts = Counter(
        (item.daily_report_phrase for item in sorted_items)
    )
    summary_candidates: list[str] = []
    for candidate in candidates:
        if follow_up_phrase_counts[candidate] > 0:
            follow_up_phrase_counts[candidate] -= 1
        else:
            summary_candidates.append(candidate)
    return [item.daily_report_phrase for item in sorted_items] + summary_candidates


def inspect_frame(dataframe, current_date, profile):
    file_name = "requirements"
    entry = {"sheet_name": file_name}
    report_type = "daily"
    file_results = []
    items, quality = map_dataframe_to_work_items(
        dataframe, profile, source_table=file_name
    )
    field_mapping = quality_to_field_mapping(dataframe, profile)
    snapshot_changes = []
    today_new_items = []
    snapshot_info = detected_snapshot_changes = None
    follow_up, report_candidates, private_confirmations = run_rules(
        items,
        profile,
        current_date,
        snapshot_changes=snapshot_changes,
        report_type=report_type,
    )
    for follow_up_item in follow_up:
        follow_up_item.file_name = file_name
    file_results.append(
        ProjectFileResult(
            file_name=file_name,
            sheet_name=str(entry.get("sheet_name", file_name)),
            project_key=profile.key,
            project_name=profile.name,
            project_type=profile.type,
            report_policy=profile.report_policy,
            summary=build_file_summary(items, follow_up, snapshot_changes),
            field_mapping=field_mapping,
            data_quality=quality,
            follow_up_items=follow_up,
            report_candidates=report_candidates,
            private_confirmations=private_confirmations,
            work_items=items,
            snapshot_changes=snapshot_changes,
        )
    )
    all_follow_up_items = [
        item for result in file_results for item in result.follow_up_items
    ]
    raw_candidates = [
        candidate for result in file_results for candidate in result.report_candidates
    ]
    merged_follow_up_items = sort_follow_up_items(all_follow_up_items)
    merged_candidates = sort_follow_up_candidates(
        merged_follow_up_items, raw_candidates
    )
    data_quality = merge_quality([result.data_quality for result in file_results])
    return BatchInspectResult(
        report_date=current_date.isoformat(),
        report_type=report_type,
        batch_summary=build_batch_summary(file_results),
        file_results=file_results,
        merged_follow_up_items=merged_follow_up_items,
        merged_report_candidates=merged_candidates,
        data_quality=data_quality,
        merged_today_new_items=today_new_items,
        snapshot_info=snapshot_info or {},
        snapshot_changes=detected_snapshot_changes or {},
    )
