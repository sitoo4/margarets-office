import { describe, expect, it } from "vitest";

import {
  CHARACTER_DISPLAY_WIDTH,
  CHARACTER_SPEED_PX_PER_SECOND,
  directionFromDelta,
  moveTowardsByPixels
} from "./characterWalk";

describe("characterWalk helpers", () => {
  it("chooses the dominant cardinal direction from a movement delta", () => {
    expect(directionFromDelta(20, 5)).toBe("walk-right");
    expect(directionFromDelta(-20, 5)).toBe("walk-left");
    expect(directionFromDelta(4, 20)).toBe("walk-down");
    expect(directionFromDelta(4, -20)).toBe("walk-up");
  });

  it("uses the requested 300px/s walking speed", () => {
    expect(CHARACTER_SPEED_PX_PER_SECOND).toBe(300);
  });

  it("uses the enlarged Kenney mouse display size", () => {
    expect(CHARACTER_DISPLAY_WIDTH).toBe(120);
  });

  it("moves toward a target using original image pixels without overshooting", () => {
    expect(moveTowardsByPixels({ x: 0, y: 0 }, { x: 100, y: 0 }, 150)).toEqual({
      x: 150 / 1140 * 100,
      y: 0
    });
    expect(moveTowardsByPixels({ x: 99, y: 0 }, { x: 100, y: 0 }, 150)).toEqual({ x: 100, y: 0 });
  });
});
