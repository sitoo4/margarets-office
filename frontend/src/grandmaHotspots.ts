export type GrandmaHotspotType = "milkBottle" | "window" | "envelope" | "grandma" | "computerScreen";

export interface GrandmaHotspot {
  id: string;
  type: GrandmaHotspotType;
  label: string;
  x: number;
  y: number;
  width: number;
  height: number;
  action: "showMilkLine" | "showWindowLine" | "showEnvelopeLine" | "showGrandmaMenu" | "showComputerLine";
}



export const grandmaWindowVisitorFrame = {
  x: 20,
  y: 22,
  width: 7,
  height: 6
};

export const grandmaHotspots: GrandmaHotspot[] = [
  {
    id: "grandma-window",
    type: "window",
    label: "Window",
    x: 3,
    y: 2,
    width: 94,
    height: 54,
    action: "showWindowLine"
  },
  {
    id: "grandma-computer-screen",
    type: "computerScreen",
    label: "Computer screen",
    x: 5,
    y: 48,
    width: 28,
    height: 34,
    action: "showComputerLine"
  },
  {
    id: "grandma-envelope",
    type: "envelope",
    label: "Envelope",
    x: 0,
    y: 83,
    width: 16,
    height: 8,
    action: "showEnvelopeLine"
  },
  {
    id: "grandma-milk-bottle",
    type: "milkBottle",
    label: "Milk bottle",
    x: 37.5,
    y: 73,
    width: 8,
    height: 16,
    action: "showMilkLine"
  },
  {
    id: "grandma-person",
    type: "grandma",
    label: "Grandma",
    x: 55,
    y: 55,
    width: 39,
    height: 42,
    action: "showGrandmaMenu"
  }
];
