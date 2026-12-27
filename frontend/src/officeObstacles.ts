import { CHARACTER_DISPLAY_WIDTH, type CharacterPoint } from "./characterWalk";

export type PixelRect = {
  id: string;
  label: string;
  x: number;
  y: number;
  width: number;
  height: number;
};

export const OFFICE_MAP_ORIGINAL_WIDTH = 1140;
export const OFFICE_MAP_ORIGINAL_HEIGHT = 1380;


export const officeDeskObstacles: PixelRect[] = [
  {
    id: "left-desk",
    label: "Left desk blocker",
    x: 150,
    y: 420,
    width: 272,
    height: 800
  },
  {
    id: "right-desk",
    label: "Right desk blocker",
    x: 718,
    y: 420,
    width: 272,
    height: 800
  }
];

export const officeTableLegObstacles: PixelRect[] = [
  {
    id: "left-desk-left-leg",
    label: "Left desk left leg blocker",
    x: 170,
    y: 1212,
    width: 30,
    height: 120
  },
  {
    id: "left-desk-right-leg",
    label: "Left desk right leg blocker",
    x: 374,
    y: 1212,
    width: 30,
    height: 120
  },
  {
    id: "right-desk-left-leg",
    label: "Right desk left leg blocker",
    x: 744,
    y: 1212,
    width: 30,
    height: 120
  },
  {
    id: "right-desk-right-leg",
    label: "Right desk right leg blocker",
    x: 942,
    y: 1212,
    width: 30,
    height: 120
  }
];

export const officeBoundaryObstacles: PixelRect[] = [
  {
    id: "upper-wall",
    label: "Upper wall blocker",
    x: 0,
    y: 0,
    width: 1140,
    height: 350
  },
  {
    id: "left-wall",
    label: "Left wall blocker",
    x: 0,
    y: 0,
    width: 5,
    height: 1380
  },
  {
    id: "right-wall",
    label: "Right wall blocker",
    x: 1120,
    y: 0,
    width: 10,
    height: 1380
  }
];

export const officeWalkObstacles = [
  ...officeDeskObstacles,
  ...officeTableLegObstacles,
  ...officeBoundaryObstacles
];

const obstaclePadding = 18;
const waypointGap = 34;
const graphPointTolerance = 0.5;
export const upperWallCharacterClearancePx = CHARACTER_DISPLAY_WIDTH - obstaclePadding;

export function toPercentPoint(point: { x: number; y: number }): CharacterPoint {
  return {
    x: (point.x / OFFICE_MAP_ORIGINAL_WIDTH) * 100,
    y: (point.y / OFFICE_MAP_ORIGINAL_HEIGHT) * 100
  };
}

export function toPixelPoint(point: CharacterPoint) {
  return {
    x: (point.x / 100) * OFFICE_MAP_ORIGINAL_WIDTH,
    y: (point.y / 100) * OFFICE_MAP_ORIGINAL_HEIGHT
  };
}

export function toPercentRect(rect: PixelRect) {
  return {
    x: (rect.x / OFFICE_MAP_ORIGINAL_WIDTH) * 100,
    y: (rect.y / OFFICE_MAP_ORIGINAL_HEIGHT) * 100,
    width: (rect.width / OFFICE_MAP_ORIGINAL_WIDTH) * 100,
    height: (rect.height / OFFICE_MAP_ORIGINAL_HEIGHT) * 100
  };
}

export function pointInsideRect(point: { x: number; y: number }, rect: PixelRect) {
  return point.x >= rect.x
    && point.x <= rect.x + rect.width
    && point.y >= rect.y
    && point.y <= rect.y + rect.height;
}

function expandedRect(rect: PixelRect): PixelRect {
  return {
    ...rect,
    x: rect.x - obstaclePadding,
    y: rect.y - obstaclePadding,
    width: rect.width + obstaclePadding * 2,
    height: rect.height + obstaclePadding * 2
  };
}

export function constrainWalkTarget(target: CharacterPoint) {
  const pixelTarget = toPixelPoint(target);
  const minimumUpperWallBaselineY = getMinimumUpperWallBaselineY();
  const needsUpperWallVisualClearance = pixelTarget.y < minimumUpperWallBaselineY;
  const blocker = officeWalkObstacles.find((obstacle) => pointInsideRect(pixelTarget, expandedRect(obstacle)));
  if (!blocker && !needsUpperWallVisualClearance) {
    return { adjusted: false, point: target, pixel: pixelTarget };
  }

  const activeBlocker = blocker ?? officeBoundaryObstacles.find((obstacle) => obstacle.id === "upper-wall");
  if (!activeBlocker) {
    return { adjusted: false, point: target, pixel: pixelTarget };
  }

  const preferredY = needsUpperWallVisualClearance ? minimumUpperWallBaselineY : pixelTarget.y;
  const expanded = expandedRect(activeBlocker);
  const candidates = [
    { x: pixelTarget.x, y: preferredY },
    { x: expanded.x - waypointGap, y: preferredY },
    { x: expanded.x + expanded.width + waypointGap, y: preferredY },
    { x: pixelTarget.x, y: expanded.y - waypointGap },
    { x: pixelTarget.x, y: Math.max(expanded.y + expanded.height + waypointGap, preferredY) },
    ...sideClearanceCandidatesAtY(pixelTarget, preferredY)
  ].map(clampPixelPoint);

  const nearest = candidates
    .filter((candidate) => (
      (!needsUpperWallVisualClearance || candidate.y >= minimumUpperWallBaselineY)
      && isWalkGraphPointSafe(candidate)
    ))
    .sort((left, right) => (
      distance(pixelTarget, left) - distance(pixelTarget, right)
    ))[0] ?? pixelTarget;

  return {
    adjusted: true,
    point: toPercentPoint(nearest),
    pixel: nearest
  };
}

function getMinimumUpperWallBaselineY() {
  const upperWall = officeBoundaryObstacles.find((obstacle) => obstacle.id === "upper-wall");
  if (!upperWall) return 0;

  const expanded = expandedRect(upperWall);
  return Math.min(
    OFFICE_MAP_ORIGINAL_HEIGHT,
    expanded.y + expanded.height + upperWallCharacterClearancePx
  );
}

function sideClearanceCandidatesAtY(pixelTarget: { x: number; y: number }, y: number) {
  return officeWalkObstacles.flatMap((obstacle) => {
    const expanded = expandedRect(obstacle);
    const yIntersects = y >= expanded.y && y <= expanded.y + expanded.height;
    const xIntersects = pixelTarget.x >= expanded.x && pixelTarget.x <= expanded.x + expanded.width;
    if (!xIntersects || !yIntersects) return [];

    return [
      { x: expanded.x - waypointGap, y },
      { x: expanded.x + expanded.width + waypointGap, y }
    ];
  });
}

function clampPixelPoint(point: { x: number; y: number }) {
  return {
    x: Math.max(0, Math.min(OFFICE_MAP_ORIGINAL_WIDTH, point.x)),
    y: Math.max(0, Math.min(OFFICE_MAP_ORIGINAL_HEIGHT, point.y))
  };
}

export function buildWalkPathAroundObstacles(current: CharacterPoint, target: CharacterPoint): CharacterPoint[] {
  const constrained = constrainWalkTarget(target).point;
  const startPx = toPixelPoint(current);
  const targetPx = toPixelPoint(constrained);
  const validPath = shortestVisiblePath(startPx, targetPx)
    ?? compactPixelPath([startPx, targetPx]);

  return validPath.slice(1).map(toPercentPoint);
}

export function pathPixelLength(path: CharacterPoint[]) {
  return pixelPathLength(path.map(toPixelPoint));
}

export function pathCrossesWalkObstacle(path: CharacterPoint[]) {
  return pathCrossesAnyObstacle(path.map(toPixelPoint));
}

function shortestVisiblePath(startPx: { x: number; y: number }, targetPx: { x: number; y: number }) {
  const points = uniqueGraphPoints([
    startPx,
    targetPx,
    ...upperAisleWaypoints(),
    ...officeWalkObstacles.flatMap(pointsAroundObstacle)
  ]);
  const startIndex = findPointIndex(points, startPx);
  const targetIndex = findPointIndex(points, targetPx);
  const distances = points.map(() => Number.POSITIVE_INFINITY);
  const previous = points.map(() => -1);
  const visited = new Set<number>();
  distances[startIndex] = 0;

  while (visited.size < points.length) {
    const currentIndex = distances
      .map((value, index) => ({ value, index }))
      .filter(({ index, value }) => !visited.has(index) && Number.isFinite(value))
      .sort((left, right) => left.value - right.value)[0]?.index;

    if (currentIndex === undefined) break;
    if (currentIndex === targetIndex) break;
    visited.add(currentIndex);

    points.forEach((point, index) => {
      if (index === currentIndex || visited.has(index)) return;
      if (segmentBlocked(points[currentIndex], point)) return;
      const nextDistance = distances[currentIndex] + distance(points[currentIndex], point);
      if (nextDistance < distances[index]) {
        distances[index] = nextDistance;
        previous[index] = currentIndex;
      }
    });
  }

  if (!Number.isFinite(distances[targetIndex])) return null;

  const path: Array<{ x: number; y: number }> = [];
  for (let index = targetIndex; index !== -1; index = previous[index]) {
    path.unshift(points[index]);
  }
  return compactPixelPath(path);
}

function pointsAroundObstacle(obstacle: PixelRect) {
  const expanded = expandedRect(obstacle);
  const leftX = Math.max(0, expanded.x - waypointGap);
  const rightX = Math.min(OFFICE_MAP_ORIGINAL_WIDTH, expanded.x + expanded.width + waypointGap);
  const topY = Math.max(0, expanded.y - waypointGap);
  const bottomY = Math.min(OFFICE_MAP_ORIGINAL_HEIGHT, expanded.y + expanded.height + waypointGap);

  return [
    { x: leftX, y: topY },
    { x: leftX, y: bottomY },
    { x: rightX, y: topY },
    { x: rightX, y: bottomY },
    { x: leftX, y: expanded.y + expanded.height / 2 },
    { x: rightX, y: expanded.y + expanded.height / 2 },
    { x: expanded.x + expanded.width / 2, y: topY },
    { x: expanded.x + expanded.width / 2, y: bottomY }
  ].filter(isWalkGraphPointSafe);
}

function upperAisleWaypoints() {
  const upperWall = officeBoundaryObstacles.find((obstacle) => obstacle.id === "upper-wall");
  if (!upperWall) return [];

  const upperWallBottom = expandedRect(upperWall).y + expandedRect(upperWall).height;
  const topDeskY = Math.min(...officeDeskObstacles.map((obstacle) => expandedRect(obstacle).y));
  const corridorHeight = topDeskY - upperWallBottom;
  if (corridorHeight <= 0) return [];

  const y = upperWallBottom + corridorHeight / 2;
  return officeDeskObstacles.flatMap((obstacle) => {
    const expanded = expandedRect(obstacle);
    const leftX = Math.max(0, expanded.x - waypointGap);
    const rightX = Math.min(OFFICE_MAP_ORIGINAL_WIDTH, expanded.x + expanded.width + waypointGap);
    return [
      { x: leftX, y },
      { x: expanded.x + expanded.width / 2, y },
      { x: rightX, y }
    ];
  }).filter(isWalkGraphPointSafe);
}

function isWalkGraphPointSafe(point: { x: number; y: number }) {
  return !officeWalkObstacles.some((obstacle) => pointInsideRect(point, expandedRect(obstacle)));
}

function uniqueGraphPoints(points: Array<{ x: number; y: number }>) {
  return points.reduce<Array<{ x: number; y: number }>>((uniquePoints, point) => {
    if (!uniquePoints.some((existing) => distance(existing, point) <= graphPointTolerance)) {
      uniquePoints.push(point);
    }
    return uniquePoints;
  }, []);
}

function findPointIndex(points: Array<{ x: number; y: number }>, target: { x: number; y: number }) {
  return points.findIndex((point) => distance(point, target) <= graphPointTolerance);
}

function segmentBlocked(start: { x: number; y: number }, end: { x: number; y: number }) {
  return officeWalkObstacles.some((obstacle) => segmentIntersectsRect(start, end, expandedRect(obstacle)));
}

function segmentIntersectsRect(start: { x: number; y: number }, end: { x: number; y: number }, rect: PixelRect) {
  if (pointInsideRect(start, rect) || pointInsideRect(end, rect)) return true;
  const samples = 40;
  for (let index = 1; index < samples; index += 1) {
    const ratio = index / samples;
    const point = {
      x: start.x + (end.x - start.x) * ratio,
      y: start.y + (end.y - start.y) * ratio
    };
    if (pointInsideRect(point, rect)) return true;
  }
  return false;
}

function pathCrossesAnyObstacle(path: Array<{ x: number; y: number }>) {
  return path.some((point, index) => {
    if (index === 0) return false;
    return officeWalkObstacles.some((obstacle) => (
      segmentIntersectsRect(path[index - 1], point, expandedRect(obstacle))
    ));
  });
}

function compactPixelPath(path: Array<{ x: number; y: number }>) {
  return path.filter((point, index, points) => (
    index === 0 || distance(point, points[index - 1]) > 1
  ));
}

function pixelPathLength(path: Array<{ x: number; y: number }>) {
  return path.reduce((total, point, index) => (
    index === 0 ? total : total + distance(path[index - 1], point)
  ), 0);
}

function distance(left: { x: number; y: number }, right: { x: number; y: number }) {
  return Math.hypot(left.x - right.x, left.y - right.y);
}
