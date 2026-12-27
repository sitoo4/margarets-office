export type OfficeHotspotType = "computer" | "dashboard" | "optional" | "door" | "doorbell";
export type TargetPanelMode = "grandma" | "followList" | "developerTasks" | "dashboard" | "dailyReport";

export interface OfficeHotspot {
  id: string;
  type: OfficeHotspotType;
  label: string;
  x: number;
  y: number;
  width: number;
  height: number;
  walkTarget?: {
    x: number;
    y: number;
  };
  targetPanelMode: TargetPanelMode;
  seat?: number;
  developerId?: string;
  action?:
    | "openDashboard"
    | "openDeveloperTasks"
    | "showRandomFramePhoto"
    | "showDoorLine"
    | "showDoorbellLine";
}



export function hotspotWalkTarget(hotspot: OfficeHotspot) {
  return hotspot.walkTarget ?? {
    x: hotspot.x + hotspot.width / 2,
    y: hotspot.y + hotspot.height + 1.4
  };
}

export const officeHotspots: OfficeHotspot[] = [
  {
    id: "dashboard-pick-me",
    type: "dashboard",
    label: "pick me!",
    x: 45.6,
    y: 12.8,
    width: 8.9,
    height: 10.3,
    targetPanelMode: "dashboard",
    action: "openDashboard"
  },
  {
    id: "wall-frame",
    type: "optional",
    label: "Frame",
    x: 36.7,
    y: 13.0,
    width: 5.6,
    height: 6.5,
    targetPanelMode: "grandma",
    action: "showRandomFramePhoto"
  },
  {
    id: "office-doorbell",
    type: "doorbell",
    label: "Doorbell",
    x: 65.0,
    y: 11.6,
    width: 3.0,
    height: 4.4,
    walkTarget: { x: 66.5, y: 28.8 },
    targetPanelMode: "grandma",
    action: "showDoorbellLine"
  },
  {
    id: "office-door",
    type: "door",
    label: "Door",
    x: 75.2,
    y: 2.8,
    width: 16.8,
    height: 22.6,
    targetPanelMode: "grandma",
    action: "showDoorLine"
  },
  {
    id: "left-outer-1-computer",
    type: "computer",
    label: "Computer",
    x: 16.2,
    y: 31.0,
    width: 6.5,
    height: 6.0,
    targetPanelMode: "developerTasks",
    seat: 0,
    action: "openDeveloperTasks"
  },
  {
    id: "left-outer-2-computer",
    type: "computer",
    label: "Computer",
    x: 16.2,
    y: 38.7,
    width: 6.5,
    height: 6.0,
    targetPanelMode: "developerTasks",
    seat: 1,
    action: "openDeveloperTasks"
  },
  {
    id: "left-inner-1-computer",
    type: "computer",
    label: "Computer",
    x: 28.2,
    y: 30.7,
    width: 6.8,
    height: 6.1,
    targetPanelMode: "developerTasks",
    seat: 2,
    action: "openDeveloperTasks"
  },
  {
    id: "left-inner-2-computer",
    type: "computer",
    label: "Computer",
    x: 28.2,
    y: 38.0,
    width: 6.8,
    height: 6.4,
    targetPanelMode: "developerTasks",
    seat: 3,
    action: "openDeveloperTasks"
  },
  {
    id: "left-inner-3-computer",
    type: "computer",
    label: "Computer",
    x: 28.2,
    y: 46.2,
    width: 6.8,
    height: 6.1,
    targetPanelMode: "developerTasks",
    seat: 4,
    action: "openDeveloperTasks"
  },
  {
    id: "left-inner-4-computer",
    type: "computer",
    label: "Computer",
    x: 28.2,
    y: 54.2,
    width: 6.8,
    height: 6.5,
    targetPanelMode: "developerTasks",
    seat: 5,
    action: "openDeveloperTasks"
  },
  {
    id: "left-inner-5-computer",
    type: "computer",
    label: "Computer",
    x: 28.2,
    y: 62.5,
    width: 6.8,
    height: 6.5,
    targetPanelMode: "developerTasks",
    seat: 6,
    action: "openDeveloperTasks"
  },
  {
    id: "left-inner-6-computer",
    type: "computer",
    label: "Computer",
    x: 28.2,
    y: 70.6,
    width: 6.7,
    height: 6.4,
    targetPanelMode: "developerTasks",
    seat: 7,
    action: "openDeveloperTasks"
  },
  {
    id: "left-inner-7-computer",
    type: "computer",
    label: "Computer",
    x: 28.2,
    y: 79.6,
    width: 6.7,
    height: 6.5,
    targetPanelMode: "developerTasks",
    seat: 8,
    action: "openDeveloperTasks"
  },
  {
    id: "right-inner-5-computer",
    type: "computer",
    label: "Computer",
    x: 65.3,
    y: 62.9,
    width: 6.7,
    height: 6.5,
    targetPanelMode: "developerTasks",
    seat: 9,
    action: "openDeveloperTasks"
  },
  {
    id: "right-inner-6-computer",
    type: "computer",
    label: "Computer",
    x: 65.3,
    y: 71.0,
    width: 6.7,
    height: 6.6,
    targetPanelMode: "developerTasks",
    seat: 10,
    action: "openDeveloperTasks"
  },
  {
    id: "right-inner-7-computer",
    type: "computer",
    label: "Computer",
    x: 65.8,
    y: 78.6,
    width: 6.6,
    height: 6.3,
    targetPanelMode: "developerTasks",
    seat: 11,
    action: "openDeveloperTasks"
  }
];
