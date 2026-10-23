import { describe, expect, it } from "vitest";
import { alertMessage } from "../test/fixtures";
import { alertTypeName, replyText } from "./alerts";

describe("replyText", () => {
  it("names the reply by its number and meaning", () => {
    expect(replyText(alertMessage(1, { reply_code: "3" }))).toBe("3 Decide later");
    expect(replyText(alertMessage(2, { reply_kind: "operator", reply_code: "2" }))).toBe(
      "2 Cannot do it now",
    );
  });

  it("says when a message is waiting or needs no reply", () => {
    expect(replyText(alertMessage(1))).toBe("No reply yet");
    expect(replyText(alertMessage(2, { reply_kind: "none" }))).toBe("For information");
  });
});

describe("alertTypeName", () => {
  it("names each alert type in words", () => {
    expect(alertTypeName("left_running")).toBe("Machine left running");
    expect(alertTypeName("new_type")).toBe("new type");
  });
});
