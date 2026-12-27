import catCard from "./seatCards/cat.png";
import crowCard from "./seatCards/crow.png";
import moleCard from "./seatCards/mole.png";
import toadCard from "./seatCards/toad.png";
import batCard from "./seatCards/bat.png";
import deerCard from "./seatCards/deer.png";
import rabbitCard from "./seatCards/rabbit.png";
import pigeonCard from "./seatCards/pigeon.png";
import pheasantCard from "./seatCards/pheasant.png";
import owlCard from "./seatCards/owl.png";
import harveyCard from "./seatCards/harvey.png";
import pmoCard from "./seatCards/pmo.png";
import { useEffect, useMemo, useState } from "react";

export type SnapshotMeta = {
  snapshotId: string;
  businessDate: string;
  version: string;
  dateBasis: string;
  baselineId: string | null;
  publicApproved: boolean;
};
export const roles = { owner: "研发负责人", evaluator: "评估人", createdBy: "录入人", requester: "需求对接人" };
export type Role = keyof typeof roles;
export const categories = {
  delivery: "交付风险",
  assignment: "分派确认",
  dataQuality: "资料核实",
  routine: "常规跟进"
};
export type Kind = keyof typeof categories;
export type Task = {
  target?:string;
  recordId?:string;
  taskId: string;
  source: { row: number; sheet: number };
  normalized: {status:string; [key: string]: string | number | null};
  roles: Record<Role, string[]>;
  ownerAssessment: string | null;
  followUpIds: string[];
  raw: Record<string,string | number | boolean | null>;
  ruleHits: string[];
  attention: Kind | null;
  duplicateTitle: boolean;
};
export type Risk = {
  taskId:string; label:string; level:string; rule:string; basis:string; kind:Kind;
  evidence:{field:string;column:number;present:boolean}[];
};
export type Snapshot = {
  fields:{field:string; column:number}[];
  contract:"pmo.snapshot.v1";
  snapshot:SnapshotMeta;
  tasks:Record<string,Task>;
  people:string[];
  risks:Risk[];
  followUps:Record<string,{taskId:string; personIds:string[]; question?:string; collaborators?:Record<string,string>; role:string; rule:string; candidateId:string}>;
  reportCandidates:Record<string,{taskId:string; text:string}>;
  summary:{total:number; ruleHits:number; riskTasks:number; followUps:number; reportCandidates:number;
    ruleCounts:Record<string,number>; missingOwnerByStatus:Record<string,number>; status:Record<string,number>; attention:Record<Kind,number>};
  history:{available:boolean;reason:string};
};
export type Seat = {seatId:number;personId:string;displayName:string;cardAsset:string;contactTasks:Task[]};
export const self="pmo";
export const unknown="unknown";
const fixedSeats = [
  ["P022","猫女士",catCard],["P017","乌鸦先生",crowCard],
  ["P007","鼹鼠先生",moleCard],["P001","蟾蜍先生",toadCard],["seat05","蝙蝠先生",batCard],
  ["P006","鹿先生",deerCard],["P037","兔子先生",rabbitCard],["seat08","鸽子夫人",pigeonCard],["P028","野鸡女士",pheasantCard],
  [self,"PMO",pmoCard],["P009","Mr.Owl",owlCard],["P015","哈维",harveyCard]
] as const;
// Warm the same URLs the contact panel uses, after the snapshot is ready.
function preloadSeatCards() {
  for (const [, , src] of fixedSeats) {
    const image = new Image();
    image.fetchPriority = "low";
    image.decoding = "async";
    image.src = src;
  }
}

export const titleKey=(task:Task)=>task.taskId.replace(/-demo-v1:R(\d+)$/,"-v1:R$1");
export const recordKey=(t:Task)=>t.recordId ?? t.taskId;

function communications(data:Snapshot) {
  const records=new Map<string,Task>();
  for(const [key,hit] of Object.entries(data.followUps)) {
    const source=data.tasks[hit.taskId];
    // Only the explicit stage-update rule asks the creator to act.
    const ids=hit.role==="pmo" && hit.rule!=="REQUIREMENT_EVALUATED_STATUS_NOT_UPDATED"
      ? [self] : hit.personIds.length ? hit.personIds : [hit.role==="pmo"?self:unknown];
    const recipients=[...ids,...Object.keys(hit.collaborators ?? {})];
    for(const target of new Set(recipients.map(id=>id==="P002"?"P022":id))){
      const recordId=source.taskId+"@"+target;
      const task=records.get(recordId) ?? {...source,target,recordId,followUpIds:[] as string[]};
      task.followUpIds.push(key);
      records.set(recordId,task);
    }
  }
  return [...records.values()].sort((a,b)=>priority.indexOf(a.attention!)-priority.indexOf(b.attention!) || a.source.row-b.source.row);
}
export const noOwner = (task:Task) => !task.roles.owner.length;


// Only insert manually cleared aliases and card paths. No workbook text is used here.

export {approvedTitles,approvedNotes} from "./approved";
export const daily = (t:Task) => !["挂起暂停","待结款","已完结","验收完待结款","已关闭","已结算"].includes(t.normalized.status);
export const priority = Object.keys(categories) as Kind[];

// Apply the office visibility policy once, after validating the full inspection.
export function buildOffice(snapshot:Snapshot) {
  const tasks=Object.values(snapshot.tasks).filter(t=>t.normalized.status!=="已评估待确认");
  const visible=new Set(tasks.map(t=>t.taskId));
  const risksForView=snapshot.risks.filter(hit=>visible.has(hit.taskId));
  const followUps=Object.fromEntries(Object.entries(snapshot.followUps).filter(([,hit])=>visible.has(hit.taskId)));
  const reportCandidates=Object.fromEntries(Object.entries(snapshot.reportCandidates).filter(([,entry])=>visible.has(entry.taskId)));
  const status:Record<string,number>={};
  for(const t of tasks) status[t.normalized.status]=(status[t.normalized.status]??0)+1;
  const data={...snapshot,tasks:Object.fromEntries(tasks.map(t=>[t.taskId,t])),
    risks:risksForView,followUps,reportCandidates,
    summary:{...snapshot.summary,status,total:tasks.length,ruleHits:risksForView.length,
      riskTasks:new Set(risksForView.map(hit=>hit.taskId)).size,
      followUps:Object.keys(followUps).length,reportCandidates:Object.keys(reportCandidates).length}};
  const risks = new Map<string,Risk[]>();
  for (const risk of data.risks) {
    const group = risks.get(risk.taskId) ?? [];
    group.push(risk);
    risks.set(risk.taskId, group);
  }
  const queue=communications(data);
  const seats:Seat[]=fixedSeats.map(([personId,displayName,cardAsset],seatId)=>({
    seatId,personId,displayName,cardAsset,
    contactTasks:queue.filter(t=>t.target===personId)
  }));
  const people=seats.map(s=>({id:s.personId,name:s.displayName}));
  return {data,tasks,risks,people,seats,queue};
}
export type OfficeData = ReturnType<typeof buildOffice>;

async function read<T>(path:string, signal:AbortSignal):Promise<T> {
  const response = await fetch(path,{signal,cache:"no-store",credentials:"omit",redirect:"error"});
  if (!response.ok) throw new Error("snapshot");
  return response.json();
}
const valid = (s:SnapshotMeta) => s && /^[-A-Za-z0-9_]+$/.test(s.snapshotId) &&
  /^\d{4}-\d\d-\d\d$/.test(s.businessDate) && typeof s.version === "string";

export function useSnapshots() {

  const [data,setData] = useState<Snapshot|null>(null);
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState("");
  const [request,select] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const {signal} = controller;
    async function run() {
      setLoading(true);
      setError("");
      try {
        const {snapshots} = await read<{snapshots:SnapshotMeta[]}>("/api/pmo/snapshots",signal);
        if (signal.aborted) return;
        if (!Array.isArray(snapshots) || snapshots.length!==1 || !snapshots.every(valid)) throw new Error();
        if (new Set(snapshots.map(m=>m.snapshotId)).size !== snapshots.length) throw new Error();

        const chosen = snapshots[0];
        if (!chosen) throw new Error();
        const value = await read<Snapshot>("/api/pmo/snapshots/"+encodeURIComponent(chosen.snapshotId),signal);
        if (signal.aborted) return;
        if (value.contract !== "pmo.snapshot.v1" || value.snapshot.snapshotId !== chosen.snapshotId ||
            value.snapshot.businessDate !== chosen.businessDate || value.snapshot.version !== chosen.version ||
            value.summary.ruleHits !== value.risks.length ||
            value.summary.followUps !== Object.keys(value.followUps).length ||
            value.summary.reportCandidates !== Object.keys(value.reportCandidates).length ||
            Object.keys(value.tasks).length !== value.summary.total ||
            value.risks.some(h=>!value.tasks[h.taskId]?.ruleHits.includes(h.rule)) ||
            Object.entries(value.tasks).some(([id,t]) => id !== t.taskId || t.followUpIds.some(key =>
              value.followUps[key]?.taskId !== id || value.reportCandidates[key]?.taskId !== id))) throw new Error();
        setData(value);
        preloadSeatCards();
      } catch {
        if (!signal.aborted) setError("快照加载失败，请检查本机巡检服务和文件版本。");
      } finally {
        if (!signal.aborted) setLoading(false);
      }
    }
    void run();
    return () => controller.abort();
  },[request]);
  const office = useMemo(() => data && buildOffice(data),[data]);
  return {office,loading,error,retry:()=>select(value=>value+1)};
}

export function SnapshotDate({source}:{source:ReturnType<typeof useSnapshots>}) {
  const {office,loading,error,retry}=source;
  const date=office?.data.snapshot.businessDate;
  return <div className="office-status version-area">
    <span className="header-date">{loading ? "加载中…" : date ?? "未加载"}</span>
    {error && <div role="alert" className="snapshot-error">{error} <button onClick={retry}>重试</button></div>}
  </div>;
}
