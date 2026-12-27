import { describe, expect, it } from "vitest";
import { buildOffice, type Snapshot } from "../src/enterprise";

const endpoint="http://127.0.0.1:5196/api/pmo/snapshots";
const local = async () => {
 const {snapshots}=await (await fetch(endpoint)).json();
 const s:Snapshot=await (await fetch(endpoint+"/"+snapshots[0].snapshotId)).json();
 return buildOffice(s);
};

describe("registered office: live engine contract",()=>{
 it("keeps the merged alerts distinct from contact-level checkboxes",async()=>{
   const office=await local();
   expect(office.tasks).toHaveLength(57);
   expect(new Set(office.queue.map(t=>t.taskId)).size).toBe(14);
   expect(office.queue).toHaveLength(16);
   expect(office.seats).toHaveLength(12);
   expect(office.seats.map(s=>s.contactTasks.length)).toEqual([2,3,1,1,1,2,1,1,2,1,1,0]);
   for (const row of [43,51]) {
     const pair=office.queue.filter(t=>t.source.row===row);
     expect(pair).toHaveLength(2);
     expect(pair[0].recordId).not.toBe(pair[1].recordId);
     expect(pair[0].attention).toEqual(pair[1].attention);
   }
 });
 it("binds positions independently of active work or ordering",async()=>{
  const {data,seats}=await local();
  const empty=buildOffice({...data,tasks:{},followUps:{},risks:[],reportCandidates:{},people:[...data.people].reverse()});
  expect(empty.seats.map(s=>s.personId)).toEqual(seats.map(s=>s.personId));
  expect(empty.seats.every(s=>!s.contactTasks.length)).toBe(true);
 });
});
