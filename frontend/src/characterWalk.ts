export type WalkDirection = "walk-right" | "walk-left" | "walk-down" | "walk-up";

export type CharacterPoint = {
  x: number;
  y: number;
};

export type CharacterAnimationState = "idle" | "walking";

export type WalkManifest = {
  frameDurationMs: number;
  speedPxPerSecond: number;
  idleFrame: string;
  directions: Record<WalkDirection, string[]>;
};

export const CHARACTER_FRAME_DURATION_MS = 190;
export const CHARACTER_IDLE_AFTER_ARRIVAL_DELAY_MS = 3000;
export const CHARACTER_SPEED_PX_PER_SECOND = 300;
export const CHARACTER_FRAME_STEP = 2;
export const CHARACTER_CANVAS_WIDTH = 24;
export const CHARACTER_CANVAS_HEIGHT = 24;
export const CHARACTER_DISPLAY_WIDTH = 120;
export const CHARACTER_BASELINE_Y = 24;
export const CHARACTER_INITIAL_POSITION: CharacterPoint = { x: 50, y: 72 };

export const KENNEY_PLAYER_IDLE_FRAME = "/assets/character/kenney-player/tile_0011.png";
export const KENNEY_PLAYER_WALK_FRAMES = [
  "/assets/character/kenney-player/tile_0008.png",
  "/assets/character/kenney-player/tile_0009.png",
  "/assets/character/kenney-player/tile_0010.png"
];
export const KENNEY_PLAYER_WALK_LEFT_FRAMES = [
  "/assets/character/kenney-player/tile_0008-left.png",
  "/assets/character/kenney-player/tile_0009-left.png",
  "/assets/character/kenney-player/tile_0010-left.png"
];

export const fallbackWalkManifest: WalkManifest = {
  frameDurationMs: CHARACTER_FRAME_DURATION_MS,
  speedPxPerSecond: CHARACTER_SPEED_PX_PER_SECOND,
  idleFrame: KENNEY_PLAYER_IDLE_FRAME,
  directions: {
    "walk-right": KENNEY_PLAYER_WALK_FRAMES,
    "walk-left": KENNEY_PLAYER_WALK_LEFT_FRAMES,
    "walk-down": KENNEY_PLAYER_WALK_FRAMES,
    "walk-up": KENNEY_PLAYER_WALK_FRAMES
  }
};

export function directionFromDelta(dx: number, dy: number): WalkDirection {
  if (Math.abs(dx) >= Math.abs(dy)) {
    return dx < 0 ? "walk-left" : "walk-right";
  }
  return dy < 0 ? "walk-up" : "walk-down";
}

export function moveTowardsByPixels(current: CharacterPoint, target: CharacterPoint, pixelDistance: number): CharacterPoint {
  const remaining = distanceBetweenPointsInPixels(current, target);
  if (remaining <= pixelDistance || remaining === 0) return target;
  const ratio = pixelDistance / remaining;
  return {
    x: current.x + (target.x - current.x) * ratio,
    y: current.y + (target.y - current.y) * ratio
  };
}

export function distanceBetweenPointsInPixels(current: CharacterPoint, target: CharacterPoint) {
  const dx = ((target.x - current.x) / 100) * 1140;
  const dy = ((target.y - current.y) / 100) * 1380;
  return Math.hypot(dx, dy);
}
