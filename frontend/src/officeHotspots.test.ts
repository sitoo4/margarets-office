import { describe, expect, it } from "vitest";

import { officeHotspots, hotspotWalkTarget } from "./officeHotspots";
import { officeBoundaryObstacles, pointInsideRect, toPixelPoint } from "./officeObstacles";

describe("officeHotspots", () => {
  it("does not expose the left office window as a clickable hotspot", () => {
    expect(officeHotspots.some((hotspot) => (
      hotspot.id === "office-window"
      || hotspot.label === "left window"
    ))).toBe(false);
  });

  it("uses a safe standing point below the wall for the doorbell hotspot", () => {
    const doorbell = officeHotspots.find((hotspot) => hotspot.id === "office-doorbell");
    expect(doorbell).toBeDefined();

    const target = hotspotWalkTarget(doorbell!);
    const pixelTarget = toPixelPoint(target);

    expect(pixelTarget.y).toBeGreaterThan(350);
    expect(officeBoundaryObstacles.some((obstacle) => pointInsideRect(pixelTarget, obstacle))).toBe(false);
  });
});
