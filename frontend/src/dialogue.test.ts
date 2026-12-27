import { describe, expect, it } from "vitest";

import { splitDialogueText } from "./App";

describe("splitDialogueText", () => {
  it("prefers newline-separated dialogue bubbles", () => {
    expect(splitDialogueText("Back off.\nThat's my resignation letter.")).toEqual([
      "Back off.",
      "That's my resignation letter."
    ]);
  });

  it("falls back to punctuation splitting while keeping punctuation", () => {
    expect(splitDialogueText("又怎么了？不要按。Bzzz!Stop.")).toEqual([
      "又怎么了？",
      "不要按。",
      "Bzzz!",
      "Stop."
    ]);
  });
});
