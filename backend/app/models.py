from __future__ import annotations

from datetime import date

from typing import Any

from pydantic import BaseModel

from pydantic import Field


class FollowUpItem(BaseModel):
    id: str = Field(default="", description="风险事项稳定唯一 ID，用于前端勾选状态")
    demand_name: str = Field(..., description="需求名称")
    title: str = Field(default="", description="需求名称，供前端统一读取")
    owner: str = Field(..., description="建议跟进负责人")
    assignee_role: str = Field(
        default="owner", description="实际责任角色：owner / evaluator / pmo"
    )
    rawStatus: str = Field(default="", description="原始状态")
    evaluator: str = Field(default="", description="评估人")
    quotedEffortDays: float | None = Field(default=None, description="报价人天")
    plannedEffortDays: float | None = Field(default=None, description="预计人天")
    actualEffortDays: float | None = Field(default=None, description="实际人天")
    plannedTestDate: date | None = Field(default=None, description="预计提测日期")
    plannedFinishDate: date | None = Field(default=None, description="预计完成日期")
    actualStartDate: date | None = Field(default=None, description="实际开始时间")
    actualFinishDate: date | None = Field(
        default=None, description="实际开发测试完成时间"
    )
    createdDate: date | None = Field(default=None, description="创建时间")
    tester: str = Field(default="", description="测试负责人")
    needTest: str = Field(default="", description="是否需要测试")
    documentRecordStatus: str = Field(default="", description="是否录入资料")
    releaseDate: str = Field(
        default="", description="发版日期；待验收需求在前端跟进清单展示"
    )
    acceptanceDate: str = Field(
        default="", description="验收通过日期；用于前端排序判断今日验收通过"
    )
    trigger_reason: str = Field(..., description="触发原因")
    risk_level: str = Field(..., description="风险等级：高 / 中 / 低")
    suggested_confirmation: str = Field(..., description="建议确认事项")
    suggested_action: str = Field(..., description="建议动作")
    daily_report_phrase: str = Field(..., description="模板化日报口径")
    source_row: int = Field(..., description="上传表中的原始行号，表头后从 2 开始")
    source_file: str = Field(default="", description="来源文件名 / 表名")
    file_name: str = Field(default="", description="来源文件名 / 表名，供前端统一读取")
    rule_id: str = Field(..., description="触发的规则编号")
    rule_label: str = Field(default="", description="触发规则的中文名称，用于前端展示")
    report_type: str = Field(
        default="daily", description="适用报告类型：daily / weekly / monthly"
    )
    needs_tester_sync: bool = Field(
        default=False, description="是否需要同步测试负责人（QA）"
    )
    source_project: str = Field(default="", description="来源项目 key")
    source_project_name: str = Field(default="", description="来源项目名称")
    recordId: str = Field(default="", description="Local item reference")
    project_name: str = Field(default="", description="来源项目名称，供前端统一读取")
    project_type: str = Field(default="", description="来源项目类型")
    current_status: str = Field(default="", description="当前状态")
    date_context: list[str] = Field(
        default_factory=list, description="与该风险相关的日期节点说明"
    )
    tags: list[str] = Field(default_factory=list, description="前端展示标签")


class DataQualityReport(BaseModel):
    missing_core_fields: list[str] = Field(default_factory=list)
    unmapped_columns: list[str] = Field(default_factory=list)
    ignored_columns: list[str] = Field(default_factory=list)
    duplicate_standard_fields: list[str] = Field(default_factory=list)
    empty_core_fields: dict[str, int] = Field(default_factory=dict)
    rule_warnings: list[str] = Field(default_factory=list)


class PMOWorkItem(BaseModel):
    id: str
    sourceProject: str
    sourceTable: str
    title: str = ""
    rawStatus: str = ""
    normalizedStatus: str = ""
    owner: str = ""
    requester: str = ""
    createdBy: str = ""
    evaluator: str = ""
    tester: str = ""
    dependencies: list[str] = Field(default_factory=list)
    priority: str | None = ""
    internalPriority: str = ""
    category: str = ""
    createdDate: date | None = None
    plannedStartDate: date | None = None
    plannedTestDate: date | None = None
    plannedFinishDate: date | None = None
    planDate: date | None = None
    commitmentDate: date | None = None
    actualStartDate: date | None = None
    actualFinishDate: date | None = None
    releaseDate: date | None = None
    acceptanceDate: date | None = None
    handoverDate: date | None = None
    transferredAt: date | None = None
    quoteDate: date | None = None
    quotedAt: date | None = None
    quotedEffortHours: float | None = None
    quotedHours: float | None = None
    quotedEffortDays: float | None = None
    plannedEffortDays: float | None = None
    actualEffortDays: float | None = None
    quoteConfirmed: str = ""
    reviewConfirmed: str = ""
    reviewChecked: str = ""
    needTest: str = ""
    testDone: str = ""
    settlementMonth: str = ""
    settlementStatus: str = ""
    syncStatus: str = ""
    document: str = ""
    processDocument: str = ""
    attachment: str = ""
    documentRecordStatus: str = ""
    lastUpdatedAt: date | None = None
    pmoNote: str = ""
    supplementNote: str = ""
    devProgressNote: str = ""
    remark: str = ""
    sourceRow: int = 0
    raw: dict[str, Any] = Field(default_factory=dict)


class SnapshotChange(BaseModel):
    item_id: str
    title: str
    change_types: list[str]
    previous: dict[str, Any] = Field(default_factory=dict)
    current: dict[str, Any] = Field(default_factory=dict)


class TodayNewItem(BaseModel):
    id: str
    stable_key: str
    title: str
    owner: str = ""
    rawStatus: str = ""
    current_status: str = ""
    project_name: str = ""
    project_type: str = ""
    file_name: str = ""
    sheet_name: str = ""
    source_row: int = 0
    recordId: str = ""
    rule_ids: list[str] = Field(default_factory=list)
    rule_labels: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class SnapshotInfo(BaseModel):
    has_baseline: bool = False
    baseline_date: str | None = None
    baseline_created_at: str | None = None
    current_report_date: str | None = None
    current_snapshot_saved: bool = False
    message: str = ""

    @property
    def baseline_found(self) -> bool:
        return self.has_baseline

    @property
    def baseline_report_date(self) -> str | None:
        return self.baseline_date


class SnapshotChangeItem(BaseModel):
    title: str
    owner: str = ""
    project_name: str = ""
    project_type: str = ""
    file_name: str = ""
    sheet_name: str = ""
    source_row: int = 0
    recordId: str = ""
    stable_key: str = ""
    rawStatus: str = ""
    current_status: str = ""
    old_status: str = ""
    new_status: str = ""
    confidence: str = ""


class SnapshotChanges(BaseModel):
    verification_changes: list[SnapshotChangeItem] = Field(default_factory=list)
    new_items: list[SnapshotChangeItem] = Field(default_factory=list)
    status_changes: list[SnapshotChangeItem] = Field(default_factory=list)
    completed_today: list[SnapshotChangeItem] = Field(default_factory=list)
    disappeared_items: list[SnapshotChangeItem] = Field(default_factory=list)


class ProjectFileResult(BaseModel):
    file_name: str
    sheet_name: str = Field(default="", description="来源工作表名；CSV 默认等于文件名")
    project_key: str
    project_name: str
    project_type: str
    report_policy: str
    summary: dict[str, Any]
    field_mapping: dict[str, str]
    data_quality: DataQualityReport
    follow_up_items: list[FollowUpItem]
    report_candidates: list[str]
    private_confirmations: list[str] = Field(default_factory=list)
    work_items: list[PMOWorkItem] = Field(default_factory=list)
    snapshot_changes: list[SnapshotChange] = Field(default_factory=list)
    today_new_items: list[TodayNewItem] = Field(default_factory=list)


class BatchInspectResult(BaseModel):
    project_name: str = "费控项目 PMO 智能巡检助手 V0.2"
    report_date: str
    report_type: str = "daily"
    batch_summary: dict[str, Any]
    file_results: list[ProjectFileResult]
    merged_follow_up_items: list[FollowUpItem]
    merged_report_candidates: list[str]
    data_quality: DataQualityReport
    merged_today_new_items: list[TodayNewItem] = Field(default_factory=list)
    snapshot_info: SnapshotInfo = Field(default_factory=SnapshotInfo)
    snapshot_changes: SnapshotChanges = Field(default_factory=SnapshotChanges)


class ReportItem(BaseModel):
    id: str
    report_id: str
    source_follow_up_id: str = ""
    title: str = ""
    owner: str = ""
    rawStatus: str = ""
    current_status: str = ""
    rule_id: str = ""
    rule_label: str = ""
    risk_level: str = ""
    suggested_confirmation: str = ""
    daily_report_phrase: str = ""
    source_project: str = ""
    source_project_name: str = ""
    source_file: str = ""
    source_row: int = 0
    recordId: str = ""
