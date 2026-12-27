import { describe, expect, it } from "vitest";

import {
  buildWalkPathAroundObstacles,
  constrainWalkTarget,
  pathPixelLength,
  pathCrossesWalkObstacle,
  officeBoundaryObstacles,
  officeDeskObstacles,
  officeWalkObstacles,
  officeTableLegObstacles,
  pointInsideRect,
  toPixelPoint,
  toPercentRect
} from "./officeObstacles";
import { hotspotWalkTarget, officeHotspots } from "./officeHotspots";

describe("officeObstacles", () => {
  it("constrains a walk target that lands inside a desk blocker", () => {
    const leftDesk = officeDeskObstacles.find((obstacle) => obstacle.id === "left-desk")!;
    const target = toPercentRect(leftDesk);
    const constrained = constrainWalkTarget({
      x: target.x + target.width / 2,
      y: target.y + target.height / 2
    });

    expect(pointInsideRect(constrained.pixel, leftDesk)).toBe(false);
    expect(constrained.adjusted).toBe(true);
  });

  it("keeps walk targets out of the wall and upper wall area", () => {
    const constrained = constrainWalkTarget({ x: 50, y: 12 });
    const lastPixel = {
      x: (constrained.point.x / 100) * 1140,
      y: (constrained.point.y / 100) * 1380
    };

    expect(constrained.adjusted).toBe(true);
    expect(officeBoundaryObstacles.some((obstacle) => pointInsideRect(lastPixel, obstacle))).toBe(false);
    expect(lastPixel.y).toBeGreaterThanOrEqual(370);
  });

  it("keeps the character body out of the upper wall when clicking near the top wall", () => {
    const constrained = constrainWalkTarget({ x: 50, y: 30 });

    expect(constrained.adjusted).toBe(true);
    expect(constrained.pixel.y).toBeGreaterThanOrEqual(470);
    expect(officeBoundaryObstacles.some((obstacle) => pointInsideRect(constrained.pixel, obstacle))).toBe(false);
  });

  it("pushes left office window clicks down to a safe standing area", () => {
    const constrained = constrainWalkTarget({ x: 18, y: 12 });

    expect(constrained.adjusted).toBe(true);
    expect(constrained.pixel.y).toBeGreaterThanOrEqual(470);
    expect(officeWalkObstacles.some((obstacle) => pointInsideRect(constrained.pixel, obstacle))).toBe(false);
  });

  it("keeps walk targets out of the visible upper and side walls", () => {
    const upperWallTarget = constrainWalkTarget({ x: 50, y: 26 });
    const leftWallTarget = constrainWalkTarget({ x: 0.6, y: 50 });
    const rightWallTarget = constrainWalkTarget({ x: 98.5, y: 50 });

    expect(upperWallTarget.adjusted).toBe(true);
    expect(upperWallTarget.pixel.y).toBeGreaterThanOrEqual(370);
    expect(leftWallTarget.adjusted).toBe(true);
    expect(leftWallTarget.pixel.x).toBeGreaterThan(10);
    expect(rightWallTarget.adjusted).toBe(true);
    expect(rightWallTarget.pixel.x).toBeLessThan(1120);
  });

  it("does not use the open bottom edge as a walk blocker", () => {
    expect(officeWalkObstacles.some((obstacle) => obstacle.id === "bottom-wall")).toBe(false);
  });

  it("keeps walk targets out of the visible table legs", () => {
    const leftFrontLeg = officeTableLegObstacles.find((obstacle) => obstacle.id === "left-desk-left-leg")!;
    const target = toPercentRect(leftFrontLeg);
    const constrained = constrainWalkTarget({
      x: target.x + target.width / 2,
      y: target.y + target.height / 2
    });

    expect(constrained.adjusted).toBe(true);
    expect(officeTableLegObstacles.some((obstacle) => pointInsideRect(constrained.pixel, obstacle))).toBe(false);
  });

  it("keeps walk targets out of the lower visible table leg area", () => {
    const leftFrontLeg = officeTableLegObstacles.find((obstacle) => obstacle.id === "left-desk-left-leg")!;
    const constrained = constrainWalkTarget({
      x: ((leftFrontLeg.x + leftFrontLeg.width / 2) / 1140) * 100,
      y: 96
    });

    expect(constrained.adjusted).toBe(true);
    expect(officeTableLegObstacles.some((obstacle) => pointInsideRect(constrained.pixel, obstacle))).toBe(false);
  });

  it("keeps generated paths from crossing desks or table legs", () => {
    const current = { x: 50, y: 92 };
    const path = buildWalkPathAroundObstacles({ x: 50, y: 92 }, { x: 20, y: 52 });
    const lastPoint = path[path.length - 1];
    const lastPixel = {
      x: (lastPoint.x / 100) * 1140,
      y: (lastPoint.y / 100) * 1380
    };

    expect(pathCrossesWalkObstacle([current, ...path])).toBe(false);
    expect(officeDeskObstacles.some((obstacle) => pointInsideRect(lastPixel, obstacle))).toBe(false);
    expect(officeTableLegObstacles.some((obstacle) => pointInsideRect(lastPixel, obstacle))).toBe(false);
  });

  it("chooses a safe complete route when both left and right detours are blocked differently", () => {
    const current = { x: 50, y: 92 };
    const target = { x: 90, y: 52 };
    const path = buildWalkPathAroundObstacles(current, target);
    const lastPoint = path[path.length - 1];
    const lastPixel = toPixelPoint(lastPoint);
    const targetPixel = toPixelPoint(target);

    expect(pathCrossesWalkObstacle([current, ...path])).toBe(false);
    expect(Math.hypot(lastPixel.x - targetPixel.x, lastPixel.y - targetPixel.y)).toBeLessThanOrEqual(4);
  });

  it("keeps the clicked target as the final waypoint when avoiding multiple blockers", () => {
    const target = { x: 90, y: 40 };
    const path = buildWalkPathAroundObstacles({ x: 9, y: 91 }, target);
    const lastPoint = path[path.length - 1];
    const lastPixel = toPixelPoint(lastPoint);
    const targetPixel = toPixelPoint(target);

    expect(pathCrossesWalkObstacle([{ x: 9, y: 91 }, ...path])).toBe(false);
    expect(Math.hypot(lastPixel.x - targetPixel.x, lastPixel.y - targetPixel.y)).toBeLessThanOrEqual(4);
  });

  it("routes from the wall frame to the top-left computers through the upper aisle", () => {
    const frame = officeHotspots.find((hotspot) => hotspot.id === "wall-frame")!;
    const topLeftComputers = officeHotspots.filter((hotspot) => (
      hotspot.id === "left-outer-1-computer" || hotspot.id === "left-outer-2-computer"
    ));
    const framePath = buildWalkPathAroundObstacles({ x: 50, y: 72 }, hotspotWalkTarget(frame));
    const frameStandingPoint = framePath[framePath.length - 1];

    topLeftComputers.forEach((computer) => {
      const path = buildWalkPathAroundObstacles(frameStandingPoint, hotspotWalkTarget(computer));
      const fullPath = [frameStandingPoint, ...path];

      expect(pathCrossesWalkObstacle(fullPath)).toBe(false);
      expect(Math.max(...fullPath.map((point) => point.y))).toBeLessThan(52);
      expect(pathPixelLength(fullPath)).toBeLessThan(750);
    });
  });
});
