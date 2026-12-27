import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";

describe("Margaret's Office · enterprise shell", () => {
  beforeEach(() => {
    // Fail closed without creating any fabricated inspection records.
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, {status:503})));
  });
  afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  async function renderAndInspect() {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole("alert");
    return user;
  }

  it("offers retry without a local upload or a calendar fallback", async () => {
    const user = await renderAndInspect();
    expect(document.querySelector("input[type=file]")).toBeNull();
    expect(screen.queryByText(/UPLOAD FILES/)).toBeNull();
    expect(screen.getByRole("button",{name:"FOLLOW-UP QUEUE"})).toBeVisible();
    expect(screen.queryByRole("button",{name:"REVIEW CENTER"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button",{name:/业务快照/})).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
    await user.click(screen.getByRole("button",{name:"重试"}));
    await screen.findByRole("alert");
    const requests = vi.mocked(fetch).mock.calls.filter(([path])=>String(path).startsWith("/api/"));
    expect(requests.length).toBeGreaterThanOrEqual(2);
    expect(requests.every(([path])=>path==="/api/pmo/snapshots")).toBe(true);
  });

  async function arriveCharacterWalker() {
    await act(async () => { window.dispatchEvent(new CustomEvent("character-walker-arrived")); });
  }

  it("starts on the grandma panel, supports grandma image hotspots, and keeps object clicks on the grandma page", async () => {
    const user = await renderAndInspect();

    expect(screen.getByRole("region", { name: "办公室地图热点区" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "奶奶功能面板" })).toBeInTheDocument();
    const officeFrame = screen.getByTestId("office-map-frame");
    expect(officeFrame).toContainElement(screen.getByAltText("左侧办公室地图"));
    expect(screen.getByTestId("grandma-frame")).toBeInTheDocument();
    expect(screen.getByAltText("奶奶电脑桌")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "关闭功能面板" })).not.toBeInTheDocument();

    vi.useFakeTimers();
    fireEvent.click(screen.getByRole("button", { name: /Milk bottle/ }));
    expect(screen.getByTestId("grandma-click-spark-grandma-milk-bottle")).toBeInTheDocument();
    expect(screen.getByText("That's my milk.")).toBeInTheDocument();
    expect(screen.queryByText("I have osteoporosis.")).not.toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(1999);
    });
    expect(screen.queryByText("I have osteoporosis.")).not.toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(1);
    });
    expect(screen.getByText("I have osteoporosis.")).toBeInTheDocument();
    const milkDialogList = screen.getByRole("region", { name: "奶奶功能面板" }).querySelector(".grandma-dialog-list");
    expect(milkDialogList).not.toBeNull();
    expect(Array.from(milkDialogList!.querySelectorAll(".grandma-dialog")).map((bubble) => bubble.textContent)).toEqual([
      "That's my milk.",
      "I have osteoporosis."
    ]);
    expect(screen.getByAltText("奶奶电脑桌")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Computer screen/ }));
    const computerDialogList = screen.getByRole("region", { name: "奶奶功能面板" }).querySelector(".grandma-dialog-list");
    expect(screen.queryByText("This one has survived enough.")).not.toBeInTheDocument();
    await act(async () => {
      vi.advanceTimersByTime(2000);
    });
    expect(Array.from(computerDialogList!.querySelectorAll(".grandma-dialog")).map((bubble) => bubble.textContent)).toEqual([
      "Use the computer on the map, not mine.",
      "This one has survived enough."
    ]);

    fireEvent.click(screen.getByRole("button", { name: /Grandma/ }));
    const menuList = screen.getByRole("region", { name: "奶奶功能面板" }).querySelector(".grandma-dialog-list");
    expect(menuList?.querySelector(".grandma-menu")).toBeNull();
    expect(menuList?.querySelectorAll(".grandma-menu-option")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Today’s contacts" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Project Dashboard" })).toBeInTheDocument();
  });

  it("shows a random frame photo in the grandma area from the left office frame hotspot", async () => {
    const user = await renderAndInspect();
    const randomSpy = vi.spyOn(Math, "random");
    randomSpy.mockReturnValueOnce(0).mockReturnValueOnce(0.99);

    expect(screen.getByAltText("奶奶电脑桌")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Frame" }));
    expect(screen.queryByRole("region", { name: "相框照片展示" })).not.toBeInTheDocument();
    expect(screen.getByTestId("character-walker")).toHaveAttribute("data-state", "walking");
    await arriveCharacterWalker();
    expect(screen.getByRole("region", { name: "相框照片展示" })).toBeInTheDocument();
    expect(screen.queryByAltText("相框边框")).not.toBeInTheDocument();
    expect(screen.getByAltText("随机相框照片")).toHaveAttribute("src", "/assets/frame-photos/frame-01.jpg");
    expect(screen.queryByText("Don't stare.")).not.toBeInTheDocument();
    expect(screen.queryByText("Click something useful.")).not.toBeInTheDocument();
    expect(screen.queryByAltText("奶奶电脑桌")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Frame" }));
    await arriveCharacterWalker();
    expect(screen.getByAltText("随机相框照片")).toHaveAttribute("src", "/assets/frame-photos/frame-10.jpg");
    expect(screen.queryByRole("button", { name: "关闭功能面板" })).not.toBeInTheDocument();

    randomSpy.mockRestore();
  });

  it("uses left office door and doorbell hotspots for grandma dialogue without opening feature panels", async () => {
    const user = await renderAndInspect();
    const officeRegion = screen.getByRole("region", { name: "办公室地图热点区" });

    await user.click(screen.getByRole("button", { name: "Door" }));
    expect(screen.queryByText("GO TO HELL")).not.toBeInTheDocument();
    expect(screen.getByTestId("character-walker")).toHaveAttribute("data-state", "walking");
    await arriveCharacterWalker();
    expect(screen.getByText("GO TO HELL")).toBeInTheDocument();
    expect(screen.queryByText("又怎么了？")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "关闭功能面板" })).not.toBeInTheDocument();

    vi.useFakeTimers();
    fireEvent.click(within(officeRegion).getByRole("button", { name: "Doorbell" }));
    expect(within(officeRegion).queryAllByText("bzzz")).toHaveLength(0);
    await arriveCharacterWalker();
    expect(within(officeRegion).getAllByText("bzzz")).toHaveLength(1);
    expect(screen.queryByText("DO NOT PUSH THIS BUTTON")).not.toBeInTheDocument();
    expect(screen.queryByText("Don't stare.")).not.toBeInTheDocument();
    expect(screen.queryByText("Click something useful.")).not.toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(1999);
    });
    expect(within(officeRegion).getAllByText("bzzz")).toHaveLength(1);
    expect(screen.queryByText("DO NOT PUSH THIS BUTTON")).not.toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(1);
    });
    expect(within(officeRegion).getAllByText("bzzz")).toHaveLength(2);
    expect(screen.queryByText("DO NOT PUSH THIS BUTTON")).not.toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(2999);
    });
    expect(screen.queryByText("DO NOT PUSH THIS BUTTON")).not.toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(1);
    });
    expect(screen.getByText("DO NOT PUSH THIS BUTTON")).toBeInTheDocument();
    expect(within(officeRegion).getAllByText("bzzz")).toHaveLength(2);

    await act(async () => {
      vi.advanceTimersByTime(4999);
    });
    expect(within(officeRegion).getAllByText("bzzz")).toHaveLength(2);

    await act(async () => {
      vi.advanceTimersByTime(1);
    });
    expect(within(officeRegion).queryAllByText("bzzz")).toHaveLength(0);
    expect(screen.queryByRole("button", { name: "关闭功能面板" })).not.toBeInTheDocument();
  });

  it("does not expose a clickable left office window hotspot", async () => {
    await renderAndInspect();
    const officeRegion = screen.getByRole("region", { name: "办公室地图热点区" });

    expect(within(officeRegion).queryByRole("button", { name: "left window" })).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "开窗访客展示" })).not.toBeInTheDocument();
    expect(within(officeRegion).queryByAltText("窗外的小黑人")).not.toBeInTheDocument();
    expect(screen.queryByText("If you're going to die, don't do it here.")).not.toBeInTheDocument();
  });

  it("shows the cutout window visitor inside the grandma window hotspot area", async () => {
    const user = await renderAndInspect();
    const grandmaFrame = screen.getByTestId("grandma-frame");

    await user.click(within(grandmaFrame).getByRole("button", { name: "Window" }));

    const visitor = within(grandmaFrame).getByRole("region", { name: "奶奶窗户小黑人展示" });
    expect(visitor).toBeInTheDocument();
    expect(within(visitor).getByAltText("窗外的小黑人")).toHaveAttribute("src", "/assets/ui/window-visitor-cutout.png");
    expect(screen.queryByText("If you're going to die, don't do it here.")).not.toBeInTheDocument();
  });

  it("moves the character walker when the office map background is clicked", async () => {
    const user = await renderAndInspect();
    const walkLayer = screen.getByTestId("office-walk-target-layer");
    vi.spyOn(walkLayer, "getBoundingClientRect").mockReturnValue({
      x: 0,
      y: 0,
      width: 1140,
      height: 1380,
      top: 0,
      right: 1140,
      bottom: 1380,
      left: 0,
      toJSON: () => ({})
    });

    fireEvent.click(walkLayer, { clientX: 560, clientY: 1030 });

    await waitFor(() => {
      expect(screen.getByTestId("character-walker")).toHaveAttribute("data-state", "walking");
    });
  });
});
