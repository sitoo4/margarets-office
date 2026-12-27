from __future__ import annotations

import json
from hashlib import sha256
import pandas as pd

from collections import Counter

from datetime import date

from typing import TypedDict

from pathlib import Path

from app.services.date_utils import is_blank

from app.services.batch import inspect_frame

from app.services.profiles import get_profile_by_key

from app.services.report_engine import PAUSED_STATUSES

from app.services.report_engine import PENDING_EVALUATION_STATUSES

from app.services.report_engine import RISK_LEVEL_RANK

from app.services.report_engine import daily_rule_matches

from app.services.baseline import detect_snapshot_changes

from app.services.work_item_mapper import DATE_FIELDS

from app.services.work_item_mapper import FLOAT_FIELDS

from app.services.work_item_mapper import map_columns_by_profile

from app.services.review import WorkflowService

PROFILE = get_profile_by_key("requirement")

SAFE_FIELDS = DATE_FIELDS | FLOAT_FIELDS | {"rawStatus"}

EVIDENCE = {
    "S02_COMMITMENT_NEAR": (
        "rawStatus",
        "commitmentDate",
        "plannedFinishDate",
        "releaseDate",
    ),
    "S15_NO_TEST_FINISH_DUE": (
        "rawStatus",
        "needTest",
        "plannedStartDate",
        "plannedFinishDate",
    ),
    "S14_PLANNED_START": ("rawStatus", "plannedStartDate"),
    "S12_ACCEPTANCE_UNCLEAR": ("rawStatus", "releaseDate", "pmoNote"),
    "S11_TEST_PROGRESS_DUE": (
        "rawStatus",
        "needTest",
        "plannedTestDate",
        "testDone",
        "plannedFinishDate",
    ),
    "REQUIREMENT_OWNER_MISSING": ("rawStatus", "owner"),
    "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED": ("rawStatus", "quotedEffortDays"),
    "REQUIREMENT_EVALUATION_EFFORT_MISSING": ("rawStatus", "quotedEffortDays"),
    "REQUIREMENT_PLANNED_START_MISSING": ("rawStatus", "plannedStartDate"),
    "S01_COMMITMENT_DUE": (
        "rawStatus",
        "commitmentDate",
        "plannedFinishDate",
        "releaseDate",
        "acceptanceDate",
    ),
    "S13_RELEASE_PLAN_UNCLEAR": (
        "rawStatus",
        "actualFinishDate",
        "releaseDate",
        "pmoNote",
    ),
}

BASIS = {
    "S02_COMMITMENT_NEAR": "临近承诺或预计完成日期，发版日期为空",
    "S15_NO_TEST_FINISH_DUE": "无测试环节，预计今天或明天完成",
    "S14_PLANNED_START": "预计今天或明天开工，尚未进入执行阶段",
    "S12_ACCEPTANCE_UNCLEAR": "发版超过一天，近期说明未覆盖验收进展",
    "S11_TEST_PROGRESS_DUE": "已到预计提测日，临近预计完成日，尚未登记测试完成",
    "REQUIREMENT_OWNER_MISSING": "当前阶段需要研发负责人，负责人列存在但值为空",
    "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED": "仍在待评估，报价人天已填写（含零）",
    "REQUIREMENT_EVALUATION_EFFORT_MISSING": "仍在待评估，报价人天为空",
    "REQUIREMENT_PLANNED_START_MISSING": "待开发且预计开始日期为空",
    "S01_COMMITMENT_DUE": "承诺或预计完成日早于业务日，无发版和验收日期，未进入结束或暂停阶段",
    "S13_RELEASE_PLAN_UNCLEAR": "实际完成已填，仍在推进，未填发版日期，近期补充说明未覆盖发版安排",
}


def members(value, role="owner"):
    return list(
        dict.fromkeys((x.strip() for x in str(value or "").split(",") if x.strip()))
    )


def owner_assessment(item, roles, rules):
    if roles["owner"]:
        return None
    if "REQUIREMENT_OWNER_MISSING" in rules:
        if "REQUIREMENT_PLANNED_START_MISSING" in rules:
            return "进入开发前需明确负责人并补排期，尚无延期证据。"
        return "评估后待确认，先核实是否达到分派条件。"
    if item.normalizedStatus in PENDING_EVALUATION_STATUSES:
        return "评估阶段可暂缺研发负责人，按报价情况跟进评估。"
    if item.normalizedStatus in PAUSED_STATUSES:
        return "暂停阶段不要求立即分派，恢复时复核。"
    raise ValueError("未登记的空负责人阶段")


def visible_value(field, value):
    if is_blank(value):
        return None
    if field in {"testDone", "needTest"}:
        literal = str(value).strip().upper()
        return literal == "TRUE" if literal in {"TRUE", "FALSE"} else None
    return value if field in SAFE_FIELDS else None


def field_lineage(frame):
    _, aliases, unknown, ignored, _ = map_columns_by_profile(frame, PROFILE)
    fields = []
    for index, column in enumerate(frame.columns, 1):
        key = aliases.get(column)
        mode = (
            "ignored"
            if column in ignored
            else "unmapped"
            if column in unknown
            else "mapped"
        )
        fields.append(
            {
                "column": index,
                "field": key,
                "mode": mode,
                "nonEmpty": int(frame[column].notna().sum()),
            }
        )
    return fields


class EnterpriseSnapshot(TypedDict):
    contract: str
    snapshot: dict
    fields: list[dict]
    tasks: dict[str, dict]
    people: list[str]
    risks: list[dict]
    followUps: dict[str, dict]
    reportCandidates: dict[str, dict]
    history: dict
    quality: dict
    summary: dict


QUESTIONS = {
    "REQUIREMENT_OWNER_MISSING": "研发负责人定了吗？",
    "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED": "确认是否已评估。",
    "REQUIREMENT_EVALUATION_EFFORT_MISSING": "补充人天信息。",
    "REQUIREMENT_PLANNED_START_MISSING": "最早何时可以开始？",
    "S01_COMMITMENT_DUE": "预计何时发版？",
    "S11_TEST_PROGRESS_DUE": "还有问题需要修复吗？",
    "S12_ACCEPTANCE_UNCLEAR": "是否完成验收？",
    "S14_PLANNED_START": "是否按计划开始？",
    "S15_NO_TEST_FINISH_DUE": "明天是否按时完成？",
}

TEST_CONTACTS = {43: "seat08", 51: "seat05"}


def communication_prompts(hit, ids, simulated):
    prompt = QUESTIONS.get(hit.rule_id, "")
    prompts = {}
    if not simulated:
        return (prompt, prompts)
    if hit.rule_id == "S11_TEST_PROGRESS_DUE" and hit.needs_tester_sync:
        tester = TEST_CONTACTS.get(hit.source_row)
        if tester:
            if tester == "seat08":
                prompt = "明天能否按时完成？"
                prompts[tester] = "测试是否通过？"
            else:
                prompts[tester] = "测试是否完成？预计还需多久？"
    elif hit.rule_id == "REQUIREMENT_EVALUATION_EFFORT_MISSING" and "P007" in ids:
        prompt = "评估为多少人天？是否欠缺材料？"
    elif hit.rule_id == "S14_PLANNED_START" and "P006" in ids:
        prompt = "今天是否按计划开始？"
    return (prompt, prompts)


def daily_output(batch, tasks, by_row, snapshot_id):
    follow_ups = {}
    sanitized = []
    role_fields = {"owner": "owner", "evaluator": "evaluator", "pmo": "createdBy"}
    for hit in batch.merged_follow_up_items:
        task_id = f"{snapshot_id}:R{hit.source_row}"
        task = tasks[task_id]
        key = f"{task_id}:{hit.rule_id}"
        if key in follow_ups or hit.rule_id not in task["ruleHits"]:
            raise ValueError("风险与源行不一致")
        role = hit.assignee_role
        ids = task["roles"][role_fields[role]]
        if hit.owner != by_row[hit.source_row].raw.get(role_fields[role]):
            ids = []
        assignee = "、".join(ids) or ("PMO" if role == "pmo" else "待指派")
        task["followUpIds"].append(key)
        prompt, collaborators = communication_prompts(
            hit, ids, snapshot_id.endswith("-" + SIMULATION)
        )
        follow_ups[key] = dict(
            taskId=task_id,
            rule=hit.rule_id,
            role=role,
            personIds=ids,
            risk=hit.risk_level,
            candidateId=key,
            question=prompt,
            collaborators=collaborators,
        )
        sanitized.append(
            hit.model_copy(
                update={
                    "id": key,
                    "title": task_id,
                    "owner": assignee,
                    "recordId": task_id,
                    "daily_report_phrase": f"{assignee} · 第 {hit.source_row} 行 · {prompt or hit.rule_label}",
                }
            )
        )
    review_items, _ = WorkflowService.prepare_daily_review(
        batch, sanitized, snapshot_id
    )
    candidates = {
        entry.source_follow_up_id: {
            "taskId": entry.recordId,
            "text": entry.daily_report_phrase,
            "reviewItemId": entry.id,
        }
        for entry in review_items
    }
    if set(candidates) != set(follow_ups):
        raise ValueError("日报候选关联错误")
    return (follow_ups, candidates)


def task_lineage(items, frame, fields, by_key, snapshot_id, day, identities=None):
    names: dict[str, str] = dict(identities or {})

    def people(value, role):
        return [
            names.setdefault(name, f"P{len(names) + 1:03d}")
            for name in members(value, role)
        ]

    risks = {}
    tasks = {}
    redacted = [
        c["column"]
        for c in fields
        if c["field"] not in SAFE_FIELDS | {"testDone", "needTest"}
    ]
    title_counts = Counter((item.title for item in items))
    for expected_row, item in enumerate(items, 2):
        if item.sourceRow != expected_row:
            raise ValueError("工作表行号出现偏移")
        if item.normalizedStatus not in PROFILE.status_mapping.values():
            raise ValueError("出现未经核准的阶段")
        row = item.sourceRow
        task_id = f"{snapshot_id}:R{row}"
        roles = {
            key: people(item.raw.get(key), key)
            for key in ("owner", "evaluator", "createdBy", "requester")
        }
        raw = {}
        for col in fields:
            index = col["column"]
            value = frame.iat[row - 2, index - 1]
            raw[str(index)] = visible_value(col["field"], value)
        tasks[task_id] = {
            "taskId": task_id,
            "source": {"sheet": 1, "row": row},
            "raw": raw,
            "redactedColumns": redacted,
            "normalized": {
                "status": item.normalizedStatus,
                **{
                    k: getattr(item, k)
                    for k in by_key
                    if k in DATE_FIELDS | FLOAT_FIELDS
                },
            },
            "roles": roles,
            "duplicateTitle": title_counts[item.title] > 1,
            "qualityFlags": [
                flag
                for flag, applies in (
                    ("ownerMissing", not roles["owner"]),
                    ("multipleOwners", len(roles["owner"]) > 1),
                    ("duplicateTitle", title_counts[item.title] > 1),
                )
                if applies
            ],
            "ruleHits": [],
            "followUpIds": [],
        }
        for hit in daily_rule_matches(item, PROFILE, day):
            code = hit.rule_id
            if code not in EVIDENCE or code not in BASIS:
                raise ValueError("未登记的规则证据，停止生成快照")
            refs = []
            for k in EVIDENCE[code]:
                value = item.raw.get(k)
                refs.append(
                    {"field": k, "column": by_key[k], "present": not is_blank(value)}
                )
            tasks[task_id]["ruleHits"].append(code)
            risks[task_id, code] = dict(
                rule=code,
                kind=ACTION_KIND[code],
                label="确认是否已评估"
                if code == "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED"
                else hit.rule_label,
                level=hit.risk_level,
                evidence=refs,
                basis=BASIS[code],
                reportDate=day.isoformat(),
            )
        task = tasks[task_id]
        task["ownerAssessment"] = owner_assessment(item, roles, task["ruleHits"])
        task["attention"] = next(
            (
                kind
                for kind in ("delivery", "assignment", "dataQuality", "routine")
                if any((ACTION_KIND[rule] == kind for rule in task["ruleHits"]))
            ),
            None,
        )
    return (tasks, names, risks, title_counts)


def project_inspection(batch, frame, version, identities=None) -> EnterpriseSnapshot:
    file = batch.file_results[0]
    items = file.work_items
    by_row = {item.sourceRow: item for item in items}
    day = date.fromisoformat(batch.report_date)
    fields = field_lineage(frame)
    by_key = {col["field"]: col["column"] for col in fields if col["field"]}
    if (
        file.project_key != PROFILE.key
        or file.report_policy != "requirement"
        or len(items) != len(frame)
    ):
        raise ValueError("需求预设或行数不一致")
    if not {"title", "rawStatus", "owner", "lastUpdatedAt"} <= by_key.keys():
        raise ValueError("缺少必需的需求列")
    snapshot_id = f"requirements-{day}-{version}"
    meta = dict(
        snapshotId=snapshot_id,
        businessDate=day.isoformat(),
        version=version,
        dateBasis="max(lastUpdatedAt)",
        source="simulation",
        profile=PROFILE.key,
        baselineId=None,
        historical=False,
        publicApproved=False,
    )
    _, info = detect_snapshot_changes(
        baseline_snapshot=None, file_results=batch.file_results, report_date=day
    )
    if info.has_baseline:
        raise ValueError("未批准历史基准")
    tasks, names, risks, title_counts = task_lineage(
        items, frame, fields, by_key, snapshot_id, day, identities
    )
    follow_ups, candidates = daily_output(batch, tasks, by_row, snapshot_id)
    grouped = Counter((t["normalized"]["status"] for t in tasks.values()))
    owner_ids = {p for task in tasks.values() for p in task["roles"]["owner"]}
    levels = Counter((h["risk"] for h in follow_ups.values()))
    task_levels = Counter(
        (
            max(
                (follow_ups[key]["risk"] for key in t["followUpIds"]),
                key=RISK_LEVEL_RANK.get,
            )
            for t in tasks.values()
            if t["followUpIds"]
        )
    )
    warnings = file.data_quality
    parsed_issues = [
        {"row": item.sourceRow, "column": by_key[k], "field": k}
        for item in items
        for k in by_key
        if k in DATE_FIELDS | FLOAT_FIELDS
        and (not is_blank(item.raw.get(k)))
        and (getattr(item, k) is None)
    ]
    issue_rows = [t["source"]["row"] for t in tasks.values() if not t["roles"]["owner"]]
    role_counts = Counter((h["role"] for h in follow_ups.values()))
    return {
        "contract": "pmo.snapshot.v1",
        "snapshot": meta,
        "fields": fields,
        "tasks": tasks,
        "people": sorted(set(names.values())),
        "risks": [dict(taskId=k, **r) for (k, _), r in risks.items()],
        "followUps": follow_ups,
        "reportCandidates": candidates,
        "history": {"available": False, "reason": info.message, "changes": None},
        "quality": {
            "missingCore": warnings.missing_core_fields,
            "warningCount": len(warnings.rule_warnings),
            "missingOwnerRows": issue_rows,
            "duplicateTitleGroups": sum((n > 1 for n in title_counts.values())),
            "stableIdAvailable": False,
            "crossPeriodKey": None,
            "ambiguousRows": [
                t["source"]["row"] for t in tasks.values() if t["duplicateTitle"]
            ],
            "multipleOwnerRows": [
                t["source"]["row"]
                for t in tasks.values()
                if len(t["roles"]["owner"]) > 1
            ],
            "unmappedColumns": [c["column"] for c in fields if c["mode"] == "unmapped"],
            "ignoredColumns": [c["column"] for c in fields if c["mode"] == "ignored"],
            "warningsWithheld": True,
            "parseIssues": parsed_issues,
            "checks": {
                "requiredColumns": "pass"
                if not warnings.missing_core_fields
                else "fail",
                "dateAndEffort": "warning" if parsed_issues else "pass",
                "personMapping": "incomplete" if issue_rows else "complete",
                "crossPeriodIdentity": "unavailable",
                "publicRelease": "blocked",
            },
        },
        "summary": {
            "total": len(tasks),
            "status": grouped,
            "ruleHits": len(risks),
            "ruleCounts": Counter((r["rule"] for r in risks.values())),
            "uniqueFollowUpTasks": len({v["taskId"] for v in follow_ups.values()}),
            "riskTasks": sum((bool(t["ruleHits"]) for t in tasks.values())),
            "followUps": len(follow_ups),
            "reportCandidates": len(candidates),
            "riskByLevel": levels,
            "riskTasksByLevel": task_levels,
            "ownerCount": len(owner_ids),
            "attention": Counter(
                (t["attention"] for t in tasks.values() if t["attention"])
            ),
            "missingOwnerByStatus": Counter(
                (
                    t["normalized"]["status"]
                    for t in tasks.values()
                    if not t["roles"]["owner"]
                )
            ),
            "followUpsByRole": role_counts,
            "ownerRows": sum((bool(t["roles"]["owner"]) for t in tasks.values())),
            "ownerLoads": {
                pid: sum((pid in t["roles"]["owner"] for t in tasks.values()))
                for pid in sorted(owner_ids)
            },
        },
    }


SIMULATION = "demo-v1"


# Pin the read-only dataset. A revision needs a fresh privacy review and a new digest.
FIXTURE_SHA256 = "765fe11738075ff253295c756ab37a69c8eaf5e96caa292f6d90780f57c032a9"


def build():
    path = Path(__file__).resolve().parents[2] / "data" / "requirements.json"
    payload = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(payload).hexdigest() != FIXTURE_SHA256:
        raise ValueError("Unrecognized demo revision")
    raw = json.loads(payload)
    for record in raw["records"]:
        for field in ("quotedEffortDays", "plannedEffortDays", "actualEffortDays"):
            if record.pop(field + "Recorded", False):
                record[field] = 0
    frame = pd.DataFrame(raw["records"], columns=raw["columns"], dtype=object)
    if frame.shape != (75, 34):
        raise ValueError("Unexpected demo schema")
    day = date.fromisoformat(max(frame["lastUpdatedAt"]))
    people = {
        v: v
        for col in ("owner", "evaluator", "createdBy", "requester")
        for cell in frame[col]
        if isinstance(cell, str)
        for v in cell.split(",")
    }
    people.update({k: k for k in ("P002", "seat05", "seat08")})
    result = inspect_frame(frame, day, PROFILE)
    inspection = project_inspection(result, frame, SIMULATION, people)
    # Retain only aggregate column presence for unmapped workbook columns.
    for col in inspection["fields"]:
        key = raw["columns"][col["column"] - 1]
        if key in raw["unusedColumnCounts"]:
            col["nonEmpty"] = raw["unusedColumnCounts"][key]
    for t in inspection["tasks"].values():
        for col in inspection["fields"]:
            field = col["field"]
            if field in FLOAT_FIELDS:
                t["normalized"][field] = None
                t["raw"][str(col["column"])] = None
                if col["column"] not in t["redactedColumns"]:
                    t["redactedColumns"].append(col["column"])
    return inspection


ACTION_KIND = {
    "S02_COMMITMENT_NEAR": "delivery",
    "S15_NO_TEST_FINISH_DUE": "delivery",
    "S14_PLANNED_START": "delivery",
    "S12_ACCEPTANCE_UNCLEAR": "delivery",
    "S11_TEST_PROGRESS_DUE": "delivery",
    "REQUIREMENT_OWNER_MISSING": "assignment",
    "REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED": "dataQuality",
    "REQUIREMENT_EVALUATION_EFFORT_MISSING": "routine",
    "REQUIREMENT_PLANNED_START_MISSING": "dataQuality",
    "S01_COMMITMENT_DUE": "delivery",
    "S13_RELEASE_PLAN_UNCLEAR": "delivery",
}
