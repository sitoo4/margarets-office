from __future__ import annotations

import hashlib

import re

from datetime import date

from datetime import timedelta

from app.models import FollowUpItem

from app.models import PMOWorkItem

from app.models import SnapshotChange

from app.services.date_utils import is_recent

from app.services.profiles import ProjectProfile

ACCEPTANCE_NOTE_KEYWORDS = [
    "验收",
    "客户确认",
    "客户反馈",
    "已通过",
    "待客户确认",
    "客户验收",
]

RELEASE_NOTE_KEYWORDS = ["发版", "上线", "发布"]

NOTE_FOLLOW_UP_KEYWORDS = [
    "再确认",
    "待确认",
    "需确认",
    "需要确认",
    "跟进",
    "反馈",
    "排期",
]

NEED_TEST_YES = {"是", "需要", "要", "true", "yes", "y", "√", "1"}

NEED_TEST_NO = {"否", "不需要", "不需", "无", "false", "no", "n", "×", "x", "0"}

TEST_DONE_YES = {
    "是",
    "已完成",
    "完成",
    "已测试",
    "通过",
    "已通过",
    "true",
    "yes",
    "y",
    "√",
    "done",
    "1",
}

DOCUMENT_RECORD_DONE = {"已录入"}

DOCUMENT_RECORD_SKIP = {"无需录入"}

DOCUMENT_RECORD_MISSING = {"未录入"}

COMPLETED_STATUSES = {"已关闭", "已完结", "已结算"}

SETTLEMENT_STATUSES = {"验收完待结款", "待结款"}

DOCUMENT_RECORD_CHECK_STATUSES = {"待发版", "待验收", "已完结"} | SETTLEMENT_STATUSES

ACTUAL_TIME_CHECK_STATUSES = {"待发版", "待验收", "待结款", "验收完待结款"}

ACTUAL_TIME_CHECK_START_DATE = date(2026, 5, 15)

PAUSED_STATUSES = {"挂起暂停"}

ALWAYS_KEEP_RULE_IDS = {
    "REQUIREMENT_STAGE_MISSING",
    "REQUIREMENT_OWNER_MISSING",
    "REQUIREMENT_PLANNED_START_MISSING",
    "REQUIREMENT_EVALUATION_EFFORT_MISSING",
    "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED",
}

RISK_LEVEL_RANK = {"高": 3, "中": 2, "低": 1}

DAILY_ACTIVE_STATUSES = {"待开发", "开发中", "测试中", "待发版", "待验收"}

PENDING_EVALUATION_STATUSES = {"待评估"}

CLOSED_OR_PAUSED = COMPLETED_STATUSES | SETTLEMENT_STATUSES | PAUSED_STATUSES

STARTED_STATUSES = (
    DAILY_ACTIVE_STATUSES - {"待开发"}
    | COMPLETED_STATUSES
    | SETTLEMENT_STATUSES
    | PAUSED_STATUSES
)


def run_rules(
    items: list[PMOWorkItem],
    profile: ProjectProfile,
    report_date: date,
    snapshot_changes: list[SnapshotChange] | None = None,
    report_type: str = "daily",
) -> tuple[list[FollowUpItem], list[str], list[str]]:
    return run_standard_rules(items, profile, report_date, report_type)


def run_standard_rules(
    items: list[PMOWorkItem],
    profile: ProjectProfile,
    report_date: date,
    report_type: str,
) -> tuple[list[FollowUpItem], list[str], list[str]]:
    return run_standard_daily(items, profile, report_date, report_type)


def run_standard_daily(
    items: list[PMOWorkItem],
    profile: ProjectProfile,
    report_date: date,
    report_type: str,
) -> tuple[list[FollowUpItem], list[str], list[str]]:
    follow_up: list[FollowUpItem] = []
    confirmations: list[str] = []
    for item in items:
        for hit in daily_item_hits(item, profile, report_date):
            hit.report_type = report_type
            follow_up.append(hit)
            confirmations.append(hit.suggested_confirmation)
    candidates = [item.daily_report_phrase for item in follow_up]
    return (follow_up, candidates, confirmations)


def daily_rule_matches(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> list[FollowUpItem]:
    triggered: list[FollowUpItem] = []
    for rule in DAILY_RULES:
        result = rule(item, profile, report_date)
        if result:
            triggered.append(result)
    return triggered


def daily_item_hits(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> list[FollowUpItem]:
    triggered = daily_rule_matches(item, profile, report_date)
    if triggered:
        document_record_hit = next(
            (
                follow_up
                for follow_up in triggered
                if follow_up.rule_id == "PMO_DOCUMENT_RECORD_MISSING"
            ),
            None,
        )
        if document_record_hit:
            return [merge_follow_up_hit(document_record_hit, triggered)]
        triggered.sort(key=lambda f: RULE_PRIORITY.get(f.rule_id, 0), reverse=True)
        top = merge_follow_up_hit(triggered[0], triggered)
        kept = [top]
        kept.extend(
            (
                merge_follow_up_hit(follow_up, [follow_up])
                for follow_up in triggered[1:]
                if follow_up.rule_id in ALWAYS_KEEP_RULE_IDS
            )
        )
        return kept
    if item.normalizedStatus in DAILY_ACTIVE_STATUSES:
        mention = rule_active_mention(item, profile, report_date)
        if mention:
            return [mention]
    return []


def merge_follow_up_hit(
    primary: FollowUpItem, triggered: list[FollowUpItem]
) -> FollowUpItem:
    primary.risk_level = highest_risk_level(triggered)
    primary.tags = normalize_follow_up_tags(primary.tags)
    return primary


def highest_risk_level(items: list[FollowUpItem]) -> str:
    return max(
        (item.risk_level for item in items),
        key=lambda risk_level: RISK_LEVEL_RANK.get(risk_level, 0),
        default="低",
    )


def normalize_follow_up_tags(tags: list[str]) -> list[str]:
    normalized: list[str] = []
    for tag in tags:
        if not tag or tag == "资料录入" or tag.startswith("同时触发:"):
            continue
        if tag not in normalized:
            normalized.append(tag)
    return normalized


def rule_note_today(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if note_mentions_today(pmo_note(item), report_date) and note_has_any(
        pmo_note(item), NOTE_FOLLOW_UP_KEYWORDS
    ):
        date_context = [f"补充说明包含今日日期 {fmt_date(report_date)}"]
        return make_follow_up(
            item,
            profile,
            "S10_NOTE_TODAY",
            "补充说明中记录了今天的日期，通常是 PMO 已记录的人工跟进节奏。",
            "中",
            "建议确认补充说明中记录的今日事项，并同步当前节点。",
            "尊重补充说明里的跟进节奏，今日同步当前进展。",
            f"{owner_prefix(item)}「{item.title}」补充说明中记录今天需要再确认，建议同步当前节点。",
            ["补充说明日期", item.normalizedStatus],
            date_context=date_context,
        )
    return None


def rule_stage_missing(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.rawStatus.strip() or item.normalizedStatus.strip():
        return None
    return make_follow_up(
        item,
        profile,
        "REQUIREMENT_STAGE_MISSING",
        "需求阶段为空，无法判断当前推进状态。",
        "高",
        "请补充需求阶段后再判断是否需要进入今日跟进。",
        "先补齐需求阶段，再进入后续规则判断。",
        f"PMO 「{item.title}」需求阶段为空，请先补充阶段后再判断后续跟进。",
        ["需求阶段缺失"],
        owner="PMO",
        assignee_role="pmo",
    )


def rule_owner_missing(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.normalizedStatus in PENDING_EVALUATION_STATUSES | CLOSED_OR_PAUSED:
        return None
    if "owner" not in item.raw:
        return None
    raw_owner = str(item.raw.get("owner") or "").strip()
    if raw_owner:
        return None
    return make_follow_up(
        item,
        profile,
        "REQUIREMENT_OWNER_MISSING",
        "当前需求缺少归序研发负责人，无法直接分派跟进。",
        "高",
        "请补充负责人，或由 PMO 确认临时跟进人。",
        "先补齐负责人，再分派具体跟进事项。",
        f"PMO 「{item.title}」负责人缺失，请补充负责人或确认临时跟进人。",
        ["负责人缺失", item.normalizedStatus],
        owner="PMO",
        assignee_role="pmo",
    )


def rule_commitment_due(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.normalizedStatus in CLOSED_OR_PAUSED:
        return None
    overdue_dates = due_date_contexts(item, report_date)
    if overdue_dates and (not item.releaseDate) and (not item.acceptanceDate):
        return make_follow_up(
            item,
            profile,
            "S01_COMMITMENT_DUE",
            "需求承诺完成时间或预计完成日期已过，发版 / 验收情况暂不清楚。",
            "高",
            "建议确认当前交付节点、发版安排，或是否需要同步新的节点。",
            "先确认当前节点，再决定是否进入群同步。",
            f"{owner_prefix(item)}「{item.title}」承诺节点已到，建议确认当前交付节点和后续安排。",
            ["DDL", item.normalizedStatus],
            date_context=overdue_dates,
        )
    return None


def rule_commitment_near(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.normalizedStatus in CLOSED_OR_PAUSED:
        return None
    near_dates = near_date_contexts(item, report_date)
    if near_dates and (not item.releaseDate):
        return make_follow_up(
            item,
            profile,
            "S02_COMMITMENT_NEAR",
            "需求承诺完成时间或预计完成日期临近，发版情况暂不明确。",
            "中",
            "建议确认当前开发、测试、发版是否仍按原计划推进。",
            "纳入今日关注清单，必要时同步负责人确认节点。",
            f"{owner_prefix(item)}「{item.title}」临近承诺节点，后续关注当前交付安排。",
            ["临近DDL", item.normalizedStatus],
            date_context=near_dates,
        )
    return None


def rule_test_progress_due(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if not has_test_track(item):
        return None
    if item.plannedTestDate is None or item.plannedTestDate > report_date:
        return None
    if is_test_done(item):
        return None
    if item.plannedFinishDate is None:
        return None
    days_to_finish = (item.plannedFinishDate - report_date).days
    if not 0 <= days_to_finish <= 1:
        return None
    date_context = [
        planned_test_context(item.plannedTestDate, report_date),
        planned_finish_context(item.plannedFinishDate, report_date),
    ]
    pmo_owner = item.createdBy or "PMO"
    return make_follow_up(
        item,
        profile,
        "S11_TEST_PROGRESS_DUE",
        f"{date_context[0]}，{date_context[1]}，测试还未完成（预计提测时间 {fmt_spaced_date(item.plannedTestDate)}，预计完成时间 {fmt_spaced_date(item.plannedFinishDate)}）",
        "中",
        "建议确认测试进度、测试是否完成，并同步测试负责人QA。",
        "确认研发与测试协同进展；如已完成测试，可同步进入发版关注。",
        f"{owner_prefix(item)}@QA 「{item.title}」预计提测日期已过、临近预计完成，建议确认测试进度。",
        ["测试", item.normalizedStatus],
        needs_tester_sync=True,
        date_context=date_context,
    )


def rule_acceptance_unclear(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.releaseDate is None:
        return None
    if item.normalizedStatus != "待验收":
        return None
    if (report_date - item.releaseDate).days <= 1:
        return None
    if note_recently_covers(pmo_note(item), ACCEPTANCE_NOTE_KEYWORDS, report_date):
        return None
    date_context = [f"发版日期 {fmt_date(item.releaseDate)}已过 1 天以上"]
    return make_follow_up(
        item,
        profile,
        "S12_ACCEPTANCE_UNCLEAR",
        "功能已发版到客户可验收环境，但补充说明中暂未看到验收进展。",
        "中",
        "建议确认客户是否已开始验收，以及是否有验收反馈。",
        "确认客户验收进展，避免把内部完成误写为客户验收完成。",
        f"{owner_prefix(item)}「{item.title}」发版后暂未看到验收进展，建议确认客户验收情况。",
        ["待验收", item.normalizedStatus],
        date_context=date_context,
    )


def rule_release_plan_unclear(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.actualFinishDate is None:
        return None
    if item.normalizedStatus not in {"开发中", "测试中", "待发版"}:
        return None
    if item.releaseDate is not None:
        return None
    if note_recently_covers(pmo_note(item), RELEASE_NOTE_KEYWORDS, report_date):
        return None
    date_context = [f"实际开发测试完成时间 {fmt_date(item.actualFinishDate)}已记录"]
    return make_follow_up(
        item,
        profile,
        "S13_RELEASE_PLAN_UNCLEAR",
        "已记录内部开发测试完成，但暂未看到发版节点或发版计划。",
        "中",
        "建议确认后续发版安排，是否已进入发版排期。",
        "转化推进确认，不指出字段缺失或信息不闭环。",
        f"{owner_prefix(item)}「{item.title}」已记录内部开发测试完成，建议确认后续发版安排。",
        ["发版", item.normalizedStatus],
        date_context=date_context,
    )


def rule_no_test_finish_due(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if has_test_track(item):
        return None
    if item.plannedStartDate is None or item.plannedFinishDate is None:
        return None
    if item.normalizedStatus in CLOSED_OR_PAUSED:
        return None
    days_to_finish = (item.plannedFinishDate - report_date).days
    if not 0 <= days_to_finish <= 1:
        return None
    date_context = [
        f"预计开始时间 {fmt_date(item.plannedStartDate)}已记录",
        f"预计完成日期 {fmt_date(item.plannedFinishDate)}临近",
    ]
    return make_follow_up(
        item,
        profile,
        "S15_NO_TEST_FINISH_DUE",
        "该需求无测试链路，已临近预计完成日期。",
        "中",
        "建议确认内部处理是否完成、是否可以进入发版或验收节点。",
        "无需询问测试进度；直接确认内部完成情况。",
        f"{owner_prefix(item)}「{item.title}」预计{fmt_date(item.plannedFinishDate)}完成且无测试链路，建议确认内部处理是否完成、可否进入发版或验收。",
        ["预计完成", item.normalizedStatus],
        date_context=date_context,
    )


def rule_planned_start(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.plannedStartDate is None:
        return None
    days_to_start = (item.plannedStartDate - report_date).days
    if days_to_start not in (0, 1):
        return None
    if item.normalizedStatus in STARTED_STATUSES:
        return None
    date_context = [f"预计开始时间 {fmt_date(item.plannedStartDate)}为今天/明天"]
    return make_follow_up(
        item,
        profile,
        "S14_PLANNED_START",
        "预计开始时间为今天或明天，需求尚未进入开发中。",
        "低",
        "建议确认该需求是否将按计划启动。",
        "关注即将开始的需求，避免排期到了启动时间却没有同步实际进展。",
        f"{owner_prefix(item)}「{item.title}」预计{fmt_date(item.plannedStartDate)}开始，建议确认是否将按计划启动。",
        ["预计开始", item.normalizedStatus],
        date_context=date_context,
    )


def rule_waiting_development_planned_start_missing(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.normalizedStatus != "待开发":
        return None
    if item.plannedStartDate is not None:
        return None
    return make_follow_up(
        item,
        profile,
        "REQUIREMENT_PLANNED_START_MISSING",
        "当前需求处于待开发阶段，但预计开始时间未填写。",
        "中",
        "请确认并补充预计开始时间。",
        "待开发需求需要先补齐预计开始时间，方便后续按启动节点跟进。",
        f"{owner_prefix(item)}「{item.title}」当前待开发，预计开始时间未填写，建议补充排期。",
        ["待开发", "预计开始时间缺失", item.normalizedStatus],
    )


def rule_pending_evaluation(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.normalizedStatus not in PENDING_EVALUATION_STATUSES:
        return None
    if item.quotedEffortDays is None:
        evaluator = item.evaluator or "@相关负责人"
        return make_follow_up(
            item,
            profile,
            "REQUIREMENT_EVALUATION_EFFORT_MISSING",
            "当前需求处于待评估阶段，报价人天未填写，评估动作可能尚未完成。",
            "中",
            "请确认是否已完成评估，并补充报价人天。",
            "提醒评估人完成评估或同步当前等待事项。",
            f"{owner_prefix_for(evaluator)}「{item.title}」当前处于待评估阶段，报价人天未填写，建议补充评估结果。",
            ["待评估", "报价人天缺失", item.normalizedStatus],
            owner=evaluator,
            assignee_role="evaluator",
        )
    owner = item.createdBy or "PMO"
    return make_follow_up(
        item,
        profile,
        "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED",
        "当前需求已填写报价人天，但状态仍为待评估。",
        "低",
        "请确认该需求是否已完成评估，是否需要更新为已评估待确认，并通知录入人处理。",
        "提醒录入人同步更新需求阶段。",
        f"{owner_prefix_for(owner)}「{item.title}」已填写报价人天但仍为待评估，建议更新为已评估待确认。",
        ["待评估", "状态待更新", item.normalizedStatus],
        owner=owner,
        assignee_role="pmo",
    )


def rule_document_record_missing(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.normalizedStatus not in DOCUMENT_RECORD_CHECK_STATUSES:
        return None
    if "documentRecordStatus" not in item.raw:
        return None
    status = item.documentRecordStatus.strip()
    if status in DOCUMENT_RECORD_DONE or status in DOCUMENT_RECORD_SKIP:
        return None
    if status and status not in DOCUMENT_RECORD_MISSING:
        return None
    if status == "未录入":
        reason = f"当前已进入「{item.normalizedStatus}」，但资料录入状态为「未录入」。"
        phrase = f"PMO 「{item.title}」当前已进入「{item.normalizedStatus}」，但资料录入状态为「未录入」，请及时补充或确认资料录入～"
    else:
        reason = f"当前已进入「{item.normalizedStatus}」，但「是否录入资料」为空。"
        phrase = f"PMO 「{item.title}」当前已进入「{item.normalizedStatus}」，但「是否录入资料」为空，请确认资料是否已录入～"
    return make_follow_up(
        item,
        profile,
        "PMO_DOCUMENT_RECORD_MISSING",
        reason,
        "高",
        "请确认资料是否已录入 / 归档。",
        "资料录入待确认，请确认是否已完成资料录入。",
        phrase,
        [item.normalizedStatus],
        owner="PMO",
        assignee_role="pmo",
    )


def rule_actual_times_missing(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    if item.normalizedStatus not in ACTUAL_TIME_CHECK_STATUSES:
        return None
    if item.createdDate is None or item.createdDate <= ACTUAL_TIME_CHECK_START_DATE:
        return None
    missing_fields = []
    if item.actualStartDate is None:
        missing_fields.append("实际开始时间")
    if item.actualFinishDate is None:
        missing_fields.append("实际开发测试完成时间")
    if not missing_fields:
        return None
    date_context = [f"创建时间 {fmt_date(item.createdDate)}晚于5月15日"]
    missing_text = "、".join(missing_fields)
    return make_follow_up(
        item,
        profile,
        "PMO_ACTUAL_TIMES_MISSING",
        f"当前需求处于「{item.normalizedStatus}」，{missing_text}未填写。",
        "中",
        f"请确认{missing_text}是否已填写。",
        "后段状态的实际时间字段待补齐，请同步确认。",
        f"{owner_prefix(item)}「{item.title}」{missing_text}待补齐，请确认。",
        [item.normalizedStatus, "实际时间待补齐"],
        date_context=date_context,
    )


def rule_active_mention(
    item: PMOWorkItem, profile: ProjectProfile, report_date: date
) -> FollowUpItem | None:
    return make_follow_up(
        item,
        profile,
        "S09_ACTIVE_MENTION",
        f"需求当前处于{item.normalizedStatus}，仍在推进链路中。",
        "低",
        "建议保持同步当前节点和下一步动作。",
        "轻量提及，无需特别催办。",
        f"{owner_prefix(item)}「{item.title}」当前处于{item.normalizedStatus}，仍在推进中，后续保持同步。",
        [item.normalizedStatus],
    )


DAILY_RULES = [
    rule_stage_missing,
    rule_owner_missing,
    rule_note_today,
    rule_commitment_due,
    rule_commitment_near,
    rule_test_progress_due,
    rule_acceptance_unclear,
    rule_release_plan_unclear,
    rule_no_test_finish_due,
    rule_waiting_development_planned_start_missing,
    rule_planned_start,
    rule_pending_evaluation,
    rule_actual_times_missing,
    rule_document_record_missing,
]

RULE_PRIORITY = {
    "REQUIREMENT_STAGE_MISSING": 120,
    "REQUIREMENT_OWNER_MISSING": 115,
    "S01_COMMITMENT_DUE": 110,
    "S11_TEST_PROGRESS_DUE": 90,
    "S12_ACCEPTANCE_UNCLEAR": 85,
    "S13_RELEASE_PLAN_UNCLEAR": 80,
    "S15_NO_TEST_FINISH_DUE": 74,
    "S02_COMMITMENT_NEAR": 72,
    "S14_PLANNED_START": 60,
    "REQUIREMENT_PLANNED_START_MISSING": 58,
    "REQUIREMENT_EVALUATION_EFFORT_MISSING": 55,
    "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED": 54,
    "PMO_ACTUAL_TIMES_MISSING": 53,
    "S10_NOTE_TODAY": 50,
    "PMO_DOCUMENT_RECORD_MISSING": 20,
    "S09_ACTIVE_MENTION": 10,
    "DATA_REPAIR_OWNER_MISSING": 95,
    "DATA_REPAIR_PLANNED_START_MISSING": 85,
    "DATA_REPAIR_PENDING": 75,
}

RULE_LABELS = {
    "BLOCKED": "任务受阻",
    "OVERDUE": "逾期未完成",
    "CLOSED_WITHOUT_EVIDENCE": "关闭后验收证据不完整",
    "REQUIREMENT_STAGE_MISSING": "需求阶段缺失",
    "REQUIREMENT_OWNER_MISSING": "负责人缺失",
    "S10_NOTE_TODAY": "今日补充说明确认",
    "S01_COMMITMENT_DUE": "承诺节点确认",
    "S11_TEST_PROGRESS_DUE": "测试进度确认",
    "S12_ACCEPTANCE_UNCLEAR": "验收进展确认",
    "S13_RELEASE_PLAN_UNCLEAR": "发版安排确认",
    "S02_COMMITMENT_NEAR": "临近承诺节点",
    "S15_NO_TEST_FINISH_DUE": "内部完成确认",
    "S14_PLANNED_START": "预计启动确认",
    "REQUIREMENT_PLANNED_START_MISSING": "预计开始时间填写确认",
    "REQUIREMENT_EVALUATION_EFFORT_MISSING": "评估报价人天确认",
    "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED": "待评估状态维护",
    "PMO_ACTUAL_TIMES_MISSING": "实际时间填写确认",
    "PMO_DOCUMENT_RECORD_MISSING": "资料录入待确认",
    "S09_ACTIVE_MENTION": "推进状态同步",
    "S20_SETTLEMENT_REVIEW": "收款闭环复核",
    "D01_DATA_REPAIR_CHANGED": "数据修复变化同步",
    "DATA_REPAIR_OWNER_MISSING": "数据修复处理人缺失",
    "DATA_REPAIR_PLANNED_START_MISSING": "数据修复预计开始确认",
    "DATA_REPAIR_PENDING": "数据修复待处理进度",
    "P01_PROJECT_DETAIL_OVERDUE": "项目明细逾期复核",
    "P02_PROJECT_DETAIL_UNFINISHED": "项目明细进展复核",
}


def make_follow_up(
    item: PMOWorkItem,
    profile: ProjectProfile,
    rule_id: str,
    trigger_reason: str,
    risk_level: str,
    suggested_confirmation: str,
    suggested_action: str,
    daily_report_phrase: str,
    tags: list[str],
    report_type: str = "daily",
    needs_tester_sync: bool = False,
    date_context: list[str] | None = None,
    owner: str | None = None,
    assignee_role: str = "owner",
) -> FollowUpItem:
    context = date_context or []
    resolved_owner = owner or item.owner or "@相关负责人"
    return FollowUpItem(
        id=make_follow_up_id(
            profile.key, item.sourceTable, item.sourceRow, rule_id, item.title
        ),
        demand_name=item.title,
        title=item.title,
        owner=resolved_owner,
        assignee_role=assignee_role,
        rawStatus=item.rawStatus,
        evaluator=item.evaluator,
        quotedEffortDays=item.quotedEffortDays,
        plannedEffortDays=item.plannedEffortDays,
        actualEffortDays=item.actualEffortDays,
        plannedTestDate=item.plannedTestDate,
        plannedFinishDate=item.plannedFinishDate,
        actualStartDate=item.actualStartDate,
        actualFinishDate=item.actualFinishDate,
        createdDate=item.createdDate,
        tester=item.tester,
        needTest=item.needTest,
        documentRecordStatus=item.documentRecordStatus,
        releaseDate=item.releaseDate.isoformat() if item.releaseDate else "",
        acceptanceDate=item.acceptanceDate.isoformat() if item.acceptanceDate else "",
        trigger_reason=trigger_reason,
        risk_level=risk_level,
        suggested_confirmation=suggested_confirmation,
        suggested_action=suggested_action,
        daily_report_phrase=daily_report_phrase,
        source_row=item.sourceRow,
        source_file=item.sourceTable,
        file_name=item.sourceTable,
        rule_id=rule_id,
        rule_label=RULE_LABELS.get(rule_id, rule_id),
        report_type=report_type,
        needs_tester_sync=needs_tester_sync,
        source_project=profile.key,
        source_project_name=profile.name,
        recordId="",
        project_name=profile.name,
        project_type=profile.type,
        current_status=item.normalizedStatus,
        date_context=context,
        tags=[tag for tag in [profile.name, profile.type, *tags] if tag],
    )


def make_follow_up_id(
    project_key: str, source_file: str, source_row: int, rule_id: str, title: str
) -> str:
    raw = f"{project_key}|{source_file}|{source_row}|{rule_id}|{title}"
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]
    return f"risk-{digest}"


def owner_prefix(item: PMOWorkItem) -> str:
    owner = item.owner or "@相关负责人"
    return owner_prefix_for(owner)


def owner_prefix_for(owner: str) -> str:
    return f"@{owner} " if not owner.startswith("@") else f"{owner} "


def pmo_note(item: PMOWorkItem) -> str:
    return item.pmoNote or item.supplementNote


def fmt_date(value: date | None) -> str:
    return f"{value.month}月{value.day}日" if value else "近期"


def fmt_spaced_date(value: date | None) -> str:
    return f"{value.month} 月 {value.day} 日" if value else "近期"


def planned_test_context(planned_test_date: date, report_date: date) -> str:
    if planned_test_date == report_date:
        return "今日为预计提测日期"
    return f"预计提测日期 {fmt_date(planned_test_date)}已过"


def planned_finish_context(planned_finish_date: date, report_date: date) -> str:
    if (planned_finish_date - report_date).days == 1:
        return "预计完成日期为明天"
    return f"预计完成日期 {fmt_date(planned_finish_date)}临近"


def due_date_contexts(item: PMOWorkItem, report_date: date) -> list[str]:
    contexts = []
    if item.commitmentDate and item.commitmentDate < report_date:
        contexts.append(f"需求承诺完成时间 {fmt_date(item.commitmentDate)}已过")
    if item.plannedFinishDate and item.plannedFinishDate < report_date:
        contexts.append(f"预计完成日期 {fmt_date(item.plannedFinishDate)}已过")
    return contexts


def near_date_contexts(item: PMOWorkItem, report_date: date) -> list[str]:
    contexts = []
    if is_recent(item.commitmentDate, report_date, future_days=2):
        contexts.append(f"需求承诺完成时间 {fmt_date(item.commitmentDate)}临近")
    if is_recent(item.plannedFinishDate, report_date, future_days=2):
        contexts.append(f"预计完成日期 {fmt_date(item.plannedFinishDate)}临近")
    return contexts


def note_mentions_today(note: str, report_date: date) -> bool:
    if not note:
        return False
    tokens = [
        f"{report_date.month}.{report_date.day}",
        f"{report_date.month:02d}.{report_date.day:02d}",
        f"{report_date.month}/{report_date.day}",
        f"{report_date.month}-{report_date.day}",
        f"{report_date.month}月{report_date.day}日",
        f"{report_date.month}月{report_date.day}",
        f"{report_date.month}月 {report_date.day}",
        report_date.isoformat(),
    ]
    return any((token in note for token in tokens))


def note_has_any(note: str, keywords: list[str]) -> bool:
    return bool(note) and any((keyword in note for keyword in keywords))


NOTE_DATE_RE = re.compile(
    "(?P<iso>\\d{4}[-/.]\\d{1,2}[-/.]\\d{1,2})|(?P<month>\\d{1,2})[./月-](?P<day>\\d{1,2})(?:日)?"
)


def note_recently_covers(
    note: str, keywords: list[str], report_date: date, recent_days: int = 2
) -> bool:
    if not note_has_any(note, keywords):
        return False
    for segment in re.split("[。；;\\n]", note):
        if not note_has_any(segment, keywords):
            continue
        for noted_date in extract_note_dates(segment, report_date):
            if noted_date >= report_date - timedelta(days=recent_days):
                return True
    return False


def extract_note_dates(note: str, report_date: date) -> list[date]:
    dates: list[date] = []
    for match in NOTE_DATE_RE.finditer(note):
        try:
            if match.group("iso"):
                normalized = match.group("iso").replace("/", "-").replace(".", "-")
                parts = [int(part) for part in normalized.split("-")]
                dates.append(date(parts[0], parts[1], parts[2]))
                continue
            month = int(match.group("month"))
            day = int(match.group("day"))
            dates.append(date(report_date.year, month, day))
        except (TypeError, ValueError):
            continue
    return dates


def is_test_done(item: PMOWorkItem) -> bool:
    return item.testDone.strip().lower() in {value.lower() for value in TEST_DONE_YES}


def needs_test_explicit(item: PMOWorkItem) -> bool | None:
    value = item.needTest.strip().lower()
    if not value:
        return None
    if value in {v.lower() for v in NEED_TEST_NO}:
        return False
    if value in {v.lower() for v in NEED_TEST_YES}:
        return True
    return None


def has_test_track(item: PMOWorkItem) -> bool:
    explicit = needs_test_explicit(item)
    if explicit is not None:
        return explicit
    if item.plannedTestDate is not None:
        return True
    if (
        item.plannedStartDate is not None
        and item.plannedFinishDate is not None
        and (item.plannedTestDate is None)
    ):
        return False
    return True
