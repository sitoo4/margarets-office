import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CharacterWalker } from "./CharacterWalker";
import { CHARACTER_IDLE_AFTER_ARRIVAL_DELAY_MS, CHARACTER_INITIAL_POSITION } from "./characterWalk";

describe("CharacterWalker", () => {
  let animationCallbacks: FrameRequestCallback[] = [];
  let now = 0;

  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 404 })));
    vi.stubGlobal("Image", class {
      src = "";
    });
    animationCallbacks = [];
    now = 0;
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback: FrameRequestCallback) => {
      animationCallbacks.push(callback);
      return animationCallbacks.length;
    });
    vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => undefined);
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  function runNextFrame(deltaMs: number) {
    const callback = animationCallbacks.shift();
    if (!callback) throw new Error("No animation frame callback was scheduled.");
    now += deltaMs;
    act(() => {
      callback(now);
    });
  }

  it("uses the Kenney idle tile when standing still", () => {
    render(<CharacterWalker path={[]} />);

    const walker = screen.getByTestId("character-walker");
    expect(walker).toHaveAttribute("data-state", "idle");
    expect(walker).toHaveAttribute("src", "/assets/character/kenney-player/tile_0011.png");
    expect(walker).toHaveStyle({
      left: `${CHARACTER_INITIAL_POSITION.x}%`,
      top: `${CHARACTER_INITIAL_POSITION.y}%`
    });
  });

  it("uses Kenney walk tiles while moving and waits before returning to the idle tile after arriving", () => {
    const onArrive = vi.fn();
    render(
      <CharacterWalker
        initialPosition={{ x: 9, y: 91 }}
        path={[{ x: 12, y: 91 }]}
        onArrive={onArrive}
      />
    );

    runNextFrame(0);
    expect(screen.getByTestId("character-walker")).toHaveAttribute("data-state", "walking");
    expect(screen.getByTestId("character-walker")).toHaveAttribute("src", "/assets/character/kenney-player/tile_0008.png");

    runNextFrame(400);
    runNextFrame(16);

    const walker = screen.getByTestId("character-walker");
    expect(onArrive).toHaveBeenCalledTimes(1);
    expect(walker).toHaveAttribute("data-state", "walking");
    expect(walker).toHaveAttribute("data-direction", "walk-right");
    expect(walker).toHaveAttribute("src", "/assets/character/kenney-player/tile_0010.png");

    act(() => {
      vi.advanceTimersByTime(CHARACTER_IDLE_AFTER_ARRIVAL_DELAY_MS - 1);
    });
    expect(walker).toHaveAttribute("data-state", "walking");
    expect(walker).toHaveAttribute("src", "/assets/character/kenney-player/tile_0010.png");

    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(walker).toHaveAttribute("data-state", "idle");
    expect(walker).toHaveAttribute("src", "/assets/character/kenney-player/tile_0011.png");
  });

  it("uses mirrored Kenney walk tiles when moving left", () => {
    render(
      <CharacterWalker
        initialPosition={{ x: 12, y: 91 }}
        path={[{ x: 9, y: 91 }]}
      />
    );

    runNextFrame(0);

    const walker = screen.getByTestId("character-walker");
    expect(walker).toHaveAttribute("data-state", "walking");
    expect(walker).toHaveAttribute("data-direction", "walk-left");
    expect(walker).toHaveAttribute("src", "/assets/character/kenney-player/tile_0008-left.png");
  });

  it("keeps walking toward targets that are farther than the pixel arrival threshold", () => {
    render(
      <CharacterWalker
        initialPosition={{ x: 9, y: 91 }}
        path={[{ x: 10.5, y: 91 }]}
      />
    );

    expect(screen.getByTestId("character-walker")).toHaveAttribute("data-state", "walking");
  });
});
