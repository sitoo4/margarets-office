from __future__ import annotations

import hashlib

from collections import Counter

from typing import Any

import pandas as pd

from app.models import DataQualityReport

from app.models import PMOWorkItem

from app.services.date_utils import clean_text

from app.services.date_utils import is_blank

from app.services.date_utils import parse_date

from app.services.profiles import IGNORED_FIELD_ALIASES

from app.services.profiles import ProjectProfile

DATE_FIELDS = {
    "plannedStartDate",
    "createdDate",
    "plannedTestDate",
    "plannedFinishDate",
    "planDate",
    "commitmentDate",
    "actualStartDate",
    "actualFinishDate",
    "releaseDate",
    "acceptanceDate",
    "handoverDate",
    "transferredAt",
    "quoteDate",
    "quotedAt",
    "lastUpdatedAt",
}

FLOAT_FIELDS = {
    "quotedEffortHours",
    "quotedHours",
    "quotedEffortDays",
    "plannedEffortDays",
    "actualEffortDays",
}


def map_dataframe_to_work_items(
    df: pd.DataFrame, profile: ProjectProfile, source_table: str
) -> tuple[list[PMOWorkItem], DataQualityReport]:
    (
        normalized_df,
        field_mapping,
        unmapped_columns,
        ignored_columns,
        duplicate_fields,
    ) = map_columns_by_profile(df, profile)
    missing_core_fields = [
        field for field in profile.core_fields if field not in normalized_df.columns
    ]
    rule_warnings: list[str] = []
    if missing_core_fields:
        rule_warnings.append(
            f"缺少核心统一字段：{', '.join(missing_core_fields)}。该项目部分规则无法完整执行。"
        )
    if duplicate_fields:
        rule_warnings.append(
            f"发现重复统一字段：{', '.join(duplicate_fields)}。系统已按每行第一个非空值合并。"
        )
    empty_core_fields: dict[str, int] = {}
    for field in profile.core_fields:
        if field in normalized_df.columns:
            empty_count = int(normalized_df[field].apply(is_blank).sum())
            if empty_count:
                empty_core_fields[field] = empty_count
    rule_warnings.extend(row_level_quality_warnings(normalized_df, profile))
    items = [
        row_to_work_item(row, profile, source_table, row_number=int(index) + 2)
        for index, row in normalized_df.iterrows()
        if not is_blank(row.get("title"))
    ]
    return (
        items,
        DataQualityReport(
            missing_core_fields=missing_core_fields,
            unmapped_columns=unmapped_columns,
            ignored_columns=ignored_columns,
            duplicate_standard_fields=duplicate_fields,
            empty_core_fields=empty_core_fields,
            rule_warnings=rule_warnings,
        ),
    )


def map_columns_by_profile(
    df: pd.DataFrame, profile: ProjectProfile
) -> tuple[pd.DataFrame, dict[str, str], list[str], list[str], list[str]]:
    alias_lookup = {
        normalize_header(alias): target
        for target, aliases in profile.field_mapping.items()
        for alias in aliases
    }
    rename_map: dict[Any, str] = {}
    field_mapping: dict[str, str] = {}
    unmapped_columns: list[str] = []
    ignored_columns: list[str] = []
    ignored_lookup = {normalize_header(alias) for alias in IGNORED_FIELD_ALIASES}
    for column in df.columns:
        original = str(column).strip()
        normalized_column = normalize_header(original)
        target = alias_lookup.get(normalized_column)
        if normalized_column in ignored_lookup:
            rename_map[column] = original
            ignored_columns.append(original)
        elif target:
            rename_map[column] = target
            field_mapping[original] = target
        else:
            rename_map[column] = original
            unmapped_columns.append(original)
    normalized = df.rename(columns=rename_map).copy()
    duplicate_fields = [
        column
        for column, count in Counter(
            (str(column) for column in normalized.columns)
        ).items()
        if count > 1
    ]
    if duplicate_fields:
        normalized = coalesce_duplicate_columns(normalized)
    return (
        normalized,
        field_mapping,
        unmapped_columns,
        ignored_columns,
        duplicate_fields,
    )


def row_level_quality_warnings(
    normalized_df: pd.DataFrame, profile: ProjectProfile
) -> list[str]:
    warnings: list[str] = []
    if "title" not in normalized_df.columns:
        return warnings
    for _, row in normalized_df.iterrows():
        title = get_text(row, "title")
        if not title:
            continue
        raw_status = get_text(row, "rawStatus")
        normalized_status = profile.status_mapping.get(raw_status, raw_status)
        owner = get_text(row, "owner")
        evaluator = get_text(row, "evaluator")
        quoted_effort = parse_float(row.get("quotedEffortDays"))
        if "rawStatus" in normalized_df.columns and (not raw_status):
            warnings.append(f"标题为「{title}」的需求阶段为空。")
        if (
            profile.type == "requirement"
            and normalized_status != "待评估"
            and ("owner" in normalized_df.columns)
            and (not owner)
        ):
            warnings.append(f"标题为「{title}」的需求研发负责人为空。")
        if (
            profile.type == "requirement"
            and normalized_status == "待评估"
            and (quoted_effort is None)
            and ("evaluator" in normalized_df.columns)
            and (not evaluator)
        ):
            warnings.append(f"标题为「{title}」的待评估需求评估人为空。")
    return warnings


def row_to_work_item(
    row: pd.Series, profile: ProjectProfile, source_table: str, row_number: int
) -> PMOWorkItem:
    raw_status = get_text(row, "rawStatus")
    normalized_status = profile.status_mapping.get(raw_status, raw_status)
    title = get_text(row, "title", "未命名事项")
    raw = {str(key): serialize_raw_value(value) for key, value in row.to_dict().items()}
    kwargs: dict[str, Any] = {
        "id": make_item_id(profile.key, source_table, title, row_number),
        "sourceProject": profile.key,
        "sourceTable": source_table,
        "title": title,
        "rawStatus": raw_status,
        "normalizedStatus": normalized_status,
        "sourceRow": row_number,
        "raw": raw,
    }
    for field in PMOWorkItem.model_fields:
        if field in {
            "id",
            "sourceProject",
            "sourceTable",
            "title",
            "rawStatus",
            "normalizedStatus",
            "sourceRow",
            "raw",
            "dependencies",
        }:
            continue
        if field in DATE_FIELDS:
            kwargs[field] = parse_date(row.get(field))
        elif field in FLOAT_FIELDS:
            kwargs[field] = parse_float(row.get(field))
        else:
            kwargs[field] = get_text(row, field)
    if not kwargs.get("supplementNote"):
        kwargs["supplementNote"] = kwargs.get("pmoNote", "")
    if not kwargs.get("remark"):
        kwargs["remark"] = kwargs.get("pmoNote", "")
    if not kwargs.get("owner"):
        kwargs["owner"] = "@相关负责人"
    return PMOWorkItem(**kwargs)


def normalize_header(value: object) -> str:
    return str(value).strip().replace("\n", "").replace(" ", "")


def coalesce_duplicate_columns(df: pd.DataFrame) -> pd.DataFrame:
    result = pd.DataFrame(index=df.index)
    for column in dict.fromkeys(df.columns):
        matching = df.loc[:, df.columns == column]
        if matching.shape[1] == 1:
            result[column] = matching.iloc[:, 0]
        else:
            result[column] = matching.apply(first_non_blank, axis=1)
    return result


def first_non_blank(values: pd.Series) -> object:
    for value in values:
        if not is_blank(value):
            return value
    return ""


def get_text(row: pd.Series, field: str, default: str = "") -> str:
    return clean_text(row.get(field), default)


def parse_float(value: object) -> float | None:
    if is_blank(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def serialize_raw_value(value: object) -> object:
    if is_blank(value):
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def make_item_id(
    profile_key: str, source_table: str, title: str, row_number: int
) -> str:
    raw = f"{profile_key}|{source_table}|{title}|{row_number}"
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]
    return f"{profile_key}-{digest}"
