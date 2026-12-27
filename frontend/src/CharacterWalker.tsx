import { useEffect, useMemo, useRef, useState } from "react";

import {
  CHARACTER_BASELINE_Y,
  CHARACTER_CANVAS_HEIGHT,
  CHARACTER_DISPLAY_WIDTH,
  CHARACTER_FRAME_DURATION_MS,
  CHARACTER_FRAME_STEP,
  CHARACTER_IDLE_AFTER_ARRIVAL_DELAY_MS,
  CHARACTER_INITIAL_POSITION,
  CHARACTER_SPEED_PX_PER_SECOND,
  type CharacterAnimationState,
  type CharacterPoint,
  distanceBetweenPointsInPixels,
  directionFromDelta,
  fallbackWalkManifest,
  moveTowardsByPixels,
  type WalkDirection,
  type WalkManifest
} from "./characterWalk";

type CharacterWalkerProps = {
  path: CharacterPoint[];
  initialPosition?: CharacterPoint;
  onPositionChange?: (position: CharacterPoint) => void;
  onArrive?: () => void;
};

const arrivalThresholdPx = 4;

export function CharacterWalker({
  path,
  initialPosition = CHARACTER_INITIAL_POSITION,
  onPositionChange,
  onArrive
}: CharacterWalkerProps) {
  const [manifest, setManifest] = useState<WalkManifest>(fallbackWalkManifest);
  const [position, setPosition] = useState<CharacterPoint>(initialPosition);
  const [direction, setDirection] = useState<WalkDirection>("walk-down");
  const [state, setState] = useState<CharacterAnimationState>("idle");
  const [frameIndex, setFrameIndex] = useState(0);
  const positionRef = useRef(position);
  const pathRef = useRef<CharacterPoint[]>(path);
  const animationFrameRef = useRef<number | null>(null);
  const lastTickRef = useRef<number | null>(null);
  const frameElapsedRef = useRef(0);
  const onArriveRef = useRef(onArrive);
  const idleDelayTimerRef = useRef<number | null>(null);

  function clearIdleDelayTimer() {
    if (idleDelayTimerRef.current !== null) {
      window.clearTimeout(idleDelayTimerRef.current);
      idleDelayTimerRef.current = null;
    }
  }

  useEffect(() => {
    onArriveRef.current = onArrive;
  }, [onArrive]);

  useEffect(() => {
    fetch("/assets/character/walk-manifest.json")
      .then((response) => {
        if (!response.ok) throw new Error("walk-manifest.json could not be loaded");
        return response.json() as Promise<WalkManifest>;
      })
      .then((data) => {
        setManifest({
          frameDurationMs: data.frameDurationMs || CHARACTER_FRAME_DURATION_MS,
          speedPxPerSecond: data.speedPxPerSecond || CHARACTER_SPEED_PX_PER_SECOND,
          idleFrame: data.idleFrame || fallbackWalkManifest.idleFrame,
          directions: {
            "walk-right": data.directions["walk-right"]?.length ? data.directions["walk-right"] : fallbackWalkManifest.directions["walk-right"],
            "walk-left": data.directions["walk-left"]?.length ? data.directions["walk-left"] : fallbackWalkManifest.directions["walk-left"],
            "walk-down": data.directions["walk-down"]?.length ? data.directions["walk-down"] : fallbackWalkManifest.directions["walk-down"],
            "walk-up": data.directions["walk-up"]?.length ? data.directions["walk-up"] : fallbackWalkManifest.directions["walk-up"]
          }
        });
      })
      .catch((error) => {
        console.warn("Character walker could not load walk-manifest.json; using fallback frame paths.", error);
      });
  }, []);

  useEffect(() => {
    [manifest.idleFrame, ...Object.values(manifest.directions).flat()].forEach((src) => {
      const image = new Image();
      image.src = src;
    });
  }, [manifest]);

  useEffect(() => {
    positionRef.current = position;
    onPositionChange?.(position);
  }, [position]);

  useEffect(() => {
    pathRef.current = path;
    const target = path[0];
    if (!target) {
      clearIdleDelayTimer();
      setState("idle");
      return;
    }

    clearIdleDelayTimer();
    const current = positionRef.current;
    const dx = target.x - current.x;
    const dy = target.y - current.y;
    if (distanceBetweenPointsInPixels(current, target) < arrivalThresholdPx) {
      idleDelayTimerRef.current = window.setTimeout(() => {
        setState("idle");
        idleDelayTimerRef.current = null;
      }, CHARACTER_IDLE_AFTER_ARRIVAL_DELAY_MS);
      return;
    }
    setDirection(directionFromDelta(dx, dy));
    setState("walking");
  }, [path]);

  useEffect(() => {
    function tick(timestamp: number) {
      const lastTick = lastTickRef.current ?? timestamp;
      const deltaMs = timestamp - lastTick;
      lastTickRef.current = timestamp;

      const currentTarget = pathRef.current[0];
      const currentPosition = positionRef.current;
      if (currentTarget) {
        const dx = currentTarget.x - currentPosition.x;
        const dy = currentTarget.y - currentPosition.y;
        const remaining = distanceBetweenPointsInPixels(currentPosition, currentTarget);
        if (remaining <= arrivalThresholdPx) {
          const arrivedDirection = directionFromDelta(dx, dy);
          setPosition(currentTarget);
          positionRef.current = currentTarget;
          const remainingPath = pathRef.current.slice(1);
          pathRef.current = remainingPath;
          if (remainingPath.length === 0) {
            setDirection(arrivedDirection);
            setFrameIndex(Math.max((manifest.directions[arrivedDirection]?.length ?? 1) - 1, 0));
            setState("walking");
            clearIdleDelayTimer();
            idleDelayTimerRef.current = window.setTimeout(() => {
              setState("idle");
              idleDelayTimerRef.current = null;
            }, CHARACTER_IDLE_AFTER_ARRIVAL_DELAY_MS);
            onArriveRef.current?.();
          } else {
            setFrameIndex(0);
          }
        } else {
          setDirection(directionFromDelta(dx, dy));
          const nextPosition = moveTowardsByPixels(
            currentPosition,
            currentTarget,
            (manifest.speedPxPerSecond || CHARACTER_SPEED_PX_PER_SECOND) * (deltaMs / 1000)
          );
          setPosition(nextPosition);
          positionRef.current = nextPosition;
          setState("walking");
          frameElapsedRef.current += deltaMs;
          if (frameElapsedRef.current >= (manifest.frameDurationMs || CHARACTER_FRAME_DURATION_MS)) {
            frameElapsedRef.current = 0;
            setFrameIndex((currentFrame) => currentFrame + CHARACTER_FRAME_STEP);
          }
        }
      }

      animationFrameRef.current = requestAnimationFrame(tick);
    }

    animationFrameRef.current = requestAnimationFrame(tick);
    return () => {
      if (animationFrameRef.current !== null) {
        cancelAnimationFrame(animationFrameRef.current);
      }
      clearIdleDelayTimer();
      lastTickRef.current = null;
    };
  }, [manifest.frameDurationMs, manifest.speedPxPerSecond]);

  const frames = manifest.directions[direction] ?? [];
  const frameSrc = useMemo(() => {
    if (!frames.length) return "";
    return state === "walking" ? frames[frameIndex % frames.length] : manifest.idleFrame;
  }, [frameIndex, frames, manifest.idleFrame, state]);

  if (!frameSrc) {
    console.warn(`Character walker has no frames for ${direction}.`);
    return null;
  }

  return (
    <img
      className="character-walker"
      data-testid="character-walker"
      data-direction={direction}
      data-state={state}
      src={frameSrc}
      alt=""
      aria-hidden="true"
      style={{
        left: `${position.x}%`,
        top: `${position.y}%`,
        width: `${(CHARACTER_DISPLAY_WIDTH / 1140) * 100}%`,
        transform: `translate(-50%, -${(CHARACTER_BASELINE_Y / CHARACTER_CANVAS_HEIGHT) * 100}%)`
      }}
    />
  );
}
