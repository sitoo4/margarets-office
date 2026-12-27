from __future__ import annotations

from dataclasses import dataclass




@dataclass(frozen=True)
class ProjectProfile:
    key: str
    name: str
    type: str
    field_mapping: dict[str, tuple[str, ...]]
    status_mapping: dict[str, str]
    core_fields: tuple[str, ...]
    report_policy: str




IGNORED_FIELD_ALIASES = tuple(
    ("reserved" + str(i) for i in (3, 4, 7, 24, 25, 26, 27, 28, 34))
)


def get_profile_by_key(key):
    if key != "requirement":
        raise ValueError("Unknown profile")
    return ProjectProfile(
        key="requirement",
        name="Office",
        type="requirement",
        field_mapping={
            k: (k,)
            for k in (
                "title",
                "rawStatus",
                "owner",
                "requester",
                "createdBy",
                "evaluator",
                "tester",
                "category",
                "createdDate",
                "plannedStartDate",
                "plannedTestDate",
                "needTest",
                "testDone",
                "plannedFinishDate",
                "commitmentDate",
                "actualStartDate",
                "actualFinishDate",
                "releaseDate",
                "acceptanceDate",
                "quotedEffortDays",
                "plannedEffortDays",
                "actualEffortDays",
                "lastUpdatedAt",
                "pmoNote",
                "devProgressNote",
                "document",
                "documentRecordStatus",
            )
        },
        status_mapping={
            "已完结": "已完结",
            "已评估待确认": "已评估待确认",
            "开发中": "开发中",
            "待发版": "待发版",
            "待开发": "待开发",
            "待结款": "待结款",
            "待评估": "待评估",
            "待验收": "待验收",
            "挂起暂停": "挂起暂停",
            "测试中": "测试中",
        },
        core_fields=("title", "rawStatus"),
        report_policy="requirement",
    )
