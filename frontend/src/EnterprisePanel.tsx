
import { useState, useRef, useEffect } from "react";
import { titleKey, approvedTitles, daily, categories, self, unknown, recordKey } from "./enterprise";
import type { Kind, Role, OfficeData, Task } from "./enterprise";

export type BusinessMode = "dashboard" | "followList" | "developerTasks";
type MetricProps = {label:string; value:number; onClick:()=>void};
function DashboardMetric({label,value,onClick}:MetricProps) {
  return <button className="dashboard-metric" onClick={onClick}>
    <strong>{value}</strong><span>{label}</span>
  </button>;
}

const kinds = Object.keys(categories) as Kind[];
type Feedback = {done?:boolean};
export type Feedbacks = Record<string,Feedback>;
export type ChangeFeedback = (id:string, update:Feedback)=>void;
type Props = {
  office:OfficeData;
  view:BusinessMode;
  member:string;
  feedback:Feedbacks;
  change:ChangeFeedback;
  open:(mode:BusinessMode,member?:string)=>void;
};

function nameFor(office:OfficeData,id:string) {
  return office.people.find(p=>p.id===id)?.name ?? id;
}
// Public text must come exclusively from a reviewed, version-scoped entry.
function heading(task:Task) {
  return approvedTitles[titleKey(task)] || "标题待审核";
}

function nextAction(task:Task,office:OfficeData) {
  const questions=task.followUpIds.map(id=>{
    const hit=office.data.followUps[id];
    return (task.target && hit.collaborators?.[task.target]) || hit.question;
  }).filter(Boolean);
  if(questions.length) return [...new Set(questions)].join(" ");
  return (office.risks.get(task.taskId) ?? []).map(hit=>hit.label).join("；");
}



const booleanText=(v:unknown)=>v===true ? "是" : v===false ? "否" : null;
function KeyFacts({task,office}:{task:Task;office:OfficeData}) {
  const status=task.normalized.status;
  const names=(role:Role)=>task.roles[role].map(id=>nameFor(office,id)).join("、");
  const owner:[string,string]=[task.roles.owner.length>1?"研发共同负责":"研发主责",names("owner") || "未分配"];
  const estimate=office.risks.get(task.taskId)?.flatMap(h=>h.evidence).find(f=>f.field==="quotedEffortDays");
  const date=(field:string)=>task.normalized[field] ?? "未填";
  const flag=(index:number)=>booleanText(task.raw[String(index)]) ?? "未记录";
  const facts:[string,string|number][]=[];
  if (["待结款","验收完待结款","已结算"].includes(status)) {
    if (task.ruleHits.includes("S20_SETTLEMENT_REVIEW")) facts.push(["验收日期",date("acceptanceDate")],["承诺完成",date("commitmentDate")]);
  } else if (status==="待验收") {
    facts.push(["发版",date("releaseDate")],["验收",date("acceptanceDate")]);
  } else if (status==="待发版" || task.followUpIds.some(id=>office.data.followUps[id].rule==="S01_COMMITMENT_DUE")) {
    facts.push(["实际完成",date("actualFinishDate")],["预计完成",date("plannedFinishDate")],
      ["发版",date("releaseDate")],["承诺完成",date("commitmentDate")]);
  } else if (status.includes("测试") || status.includes("提测")) {
    facts.push(["测试完成",flag(14)],["预计提测",date("plannedTestDate")],["预计完成",date("plannedFinishDate")]);
  } else if (task.attention==="assignment" && status!=="待开发") {
    facts.push(owner,["评估人",names("evaluator") || "未填"],["报价人天",estimate ? (estimate.present?"已填":"未填") : "已隐藏"]);
  } else if (status.includes("评估")) {
    facts.push(["评估人",names("evaluator") || "未填"],["报价人天",estimate ? (estimate.present?"已填":"未填") : "已隐藏"]);
  } else if (status.includes("开发")) {
    facts.push(["预计开始",date("plannedStartDate")],["预计完成",date("plannedFinishDate")]);
  } else if(task.roles.owner.length) facts.push(owner);
  return facts.length ? <dl className="semantic-facts">{facts.map(([name,value])=>
    <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl> : null;
}

function contactFor(task:Task,office:OfficeData,only?:string):string {
  if(task.target && !office.seats.some(p=>p.personId===task.target) && task.target!==unknown) return "无固定工位 · "+nameFor(office,task.target);
  if(task.target===self) return "PMO 自查";
  if(task.target===unknown) return "待明确联系人";
  if(task.target) return office.seats.find(p=>p.personId===task.target)?.displayName ?? "未绑定工位 · "+task.target;
  return [...new Set(office.queue.filter(t=>t.taskId===task.taskId &&
    (!only || t.followUpIds.includes(only))).map(t=>contactFor(t,office)))].join("、");
}
// Reuse the original queue's row, stage chip and checkbox. Each task owns one feedback slot.
function FollowUpRow({task,office,change,feedback}:{
  task:Task;office:OfficeData;change:ChangeFeedback;feedback:Feedback
}) {
  const ref = `R${task.source.row}`;
  const hasFollowUp = Boolean(task.recordId);
  const label = task.attention && categories[task.attention];
  return <article className={"item-row pmo-row"+(feedback.done?" handled":"")} data-ref={ref}>
    {hasFollowUp ?
      <button type="button" className="check-box raised" aria-pressed={!!feedback.done}
        onClick={()=>change(recordKey(task),{done:!feedback.done})}
        aria-label={(feedback.done ? "恢复未跟进 " : "标记已跟进 ")+ref}>{feedback.done?"✓":""}</button> : <i/>}
    <span className={"risk-sq marker-"+(task.attention ?? "none")} aria-hidden/>
    <div className="item-main">
      <div className="item-title-line">
        <strong>{heading(task)}</strong>
        {label && <span className="status-chip">{label}</span>}
      </div>
      <p className="task-ref">{hasFollowUp && <b>{contactFor(task,office)} · </b>}{task.normalized.status}{feedback.done && " · 已跟进"}</p>
      {hasFollowUp && <>
        <p className="next-step">{nextAction(task,office)}</p>
        <KeyFacts task={task} office={office}/>

      </>}
      {!hasFollowUp && <KeyFacts task={task} office={office}/>}
    </div>
  </article>;
}

function Overview({office,show}:{office:OfficeData;show:(rows:Task[],name:string)=>void}) {
  const {data,tasks,queue}=office;
  const {summary}=data;
  const active=tasks.filter(daily);
  const activeStages=new Set(active.map(t=>t.normalized.status));
  const stages=Object.entries(summary.status).sort(([a],[b])=>
    Number(activeStages.has(b))-Number(activeStages.has(a)));
  const metric=(name:string,rows:Task[]) =>
    <DashboardMetric label={name} value={rows.length} onClick={()=>show(rows,name)}/>;
  return <>
    <div className="overview-grid">
      {metric("全部需求",tasks)}{metric("日常推进",active)}{metric("今日沟通",queue)}
    </div>
    <details><summary>查看阶段分布</summary>
    <p className="tally">日常推进排除挂起暂停、待结款和已完结。点击阶段查看明细。</p>
    <div className="stages">
      {stages.map(([stage,n])=>
        <button key={stage} onClick={()=>show(tasks.filter(t=>t.normalized.status===stage),stage)}>
          <span>{stage}</span><i><b style={{width:100*n/summary.total+"%"}}/></i><strong>{n}</strong>
        </button>)}
    </div>
    </details>
    <h3>今日联系对象</h3>
    <div className="action-grid">{[...new Set(queue.map(t=>t.target))].map(id=>{
      const rows=queue.filter(t=>t.target===id);
      return <button key={id} onClick={()=>show(rows,contactFor(rows[0],office))}>{contactFor(rows[0],office)} <b>{rows.length}</b></button>;
    })}</div>
    <h3>按行动查看</h3>
    <div className="action-grid">{kinds.map(k=><button key={k}
      onClick={()=>show(queue.filter(t=>t.attention===k),categories[k])}>{categories[k]} <b>{queue.filter(t=>t.attention===k).length}</b></button>)}</div>
    <details><summary>历史变化</summary>
    <p className="history-note">{data.history.available ? data.history.reason : "暂无可比快照，新增、移出和阶段变化待核实。"}</p>
    </details>
    <details className="inspection"><summary>巡检详情</summary>
      <p>{summary.ruleHits} 次命中 · {summary.followUps} 条事项 · {summary.reportCandidates} 条日报候选</p>
      <p>观察日取自表内最后更新日期，未经导出日期核实。跟进范围覆盖全部阶段。</p>
    </details>
  </>;
}

export function EnterprisePanel(props:Props) {
  const {office,view,member,feedback,change,open}=props;
  const {queue,seats}=office;
  const person=seats.find(p=>p.personId===member);
  const [drill,setDrill]=useState<{rows:Task[];name:string}|null>(null);
  const [filter,setFilter]=useState("");

  const [progress,setProgress]=useState("all");
  const isQueue=view==="followList";
  const finished=queue.filter(t=>feedback[recordKey(t)]?.done).length;
  const title=isQueue?"今日跟进":person?.displayName ?? "项目概览";
  const kicker=isQueue?"Follow-up Queue":person?"Contact":"Project Dashboard";
  const panel = useRef<HTMLElement>(null);
  const previous = useRef(0);
  useEffect(()=>{
    if(panel.current) panel.current.scrollTop=drill ? 0 : previous.current;
  },[drill]);
  function show(rows:Task[],name:string) {
    previous.current=panel.current?.scrollTop ?? 0;
    setDrill({rows,name});
  }
  const list=(rows:Task[])=><div className="follow-list" aria-label="任务列表">
    {!rows.length && <p>当前条件下没有任务。</p>}
    {rows.flatMap(t=>t.target ? [t] : office.queue.filter(x=>x.taskId===t.taskId).concat(t.followUpIds.length?[]:[t]))
      .map(task=><FollowUpRow key={recordKey(task)} task={task} office={office}
        feedback={feedback[recordKey(task)] ?? {}} change={change}/>)}
  </div>;
  const filtered=queue.filter(t=>(!filter || filter===t.target) &&
    (progress==="all" || !!feedback[recordKey(t)]?.done===(progress==="done")));
  return <section ref={panel} className="panel-content pmo-body" aria-label={kicker}>
    <div className="panel-title"><span className="office-kicker">{kicker}</span><h2>{title}</h2></div>
    {drill ? <>
      <button onClick={()=>setDrill(null)}>← 返回{title}</button>
      <h3>{drill.name} · {drill.rows.length} 项</h3>
      {list(drill.rows)}
    </> : view==="dashboard" ? <Overview office={office} show={show}/> :
    person ? <>
      <div className="pmo-person role-card">
        <img src={person.cardAsset} alt={person.displayName+" 名片"}/>
      </div>
      {person.contactTasks.length ? list(person.contactTasks) : <p>今天没有需要确认的事项。</p>}
    </> : <>
      <p>待跟进 {queue.length-finished} · 已跟进 {finished} · 跟进标记不解除风险</p>
      <div className="pmo-tabs">
        <select aria-label="联系人" value={filter} onChange={e=>setFilter(e.target.value)}>
          <option value="">所有联系人</option>
          {[...new Set(queue.map(t=>t.target!))].map(id=>
            <option key={id} value={id}>{contactFor(queue.find(t=>t.target===id)!,office)}</option>)}
        </select>
        <select aria-label="跟进进度" value={progress} onChange={e=>setProgress(e.target.value)}>
          <option value="all">全部进度</option><option value="pending">待跟进</option><option value="done">已跟进</option>
        </select>
      </div>
      {filter ? list(filtered) : [...new Set(filtered.map(t=>t.target))].map(target=>{
        const group=filtered.filter(t=>t.target===target);
        const seat=seats.find(p=>p.personId===target);
        return <div key={target}>
          <h3>{contactFor(group[0],office)} · {group.length} 项
            {seat && <button className="seat-jump" onClick={()=>open("developerTasks",seat.personId)}>查看工位</button>}
          </h3>
          {list(group)}
        </div>;
      })}
      {!filter && filtered.length===0 && <p>没有符合条件的事项。</p>}
    </>}
  </section>;
}
