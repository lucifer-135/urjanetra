import { describe, expect, it } from "vitest";
import type { AlertDto } from "../api/types";
import { alertMessage } from "../test/fixtures";
import { alertTypeName, awaitsReply, replyText } from "./alerts";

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

describe("a message decided on the dashboard", () => {
  const onDashboard = (recommendation_status: AlertDto["recommendation_status"]) =>
    alertMessage(1, { recommendation_status });

  it("says what was decided there instead of waiting for a reply", () => {
    expect(replyText(onDashboard("approved"))).toBe("Approved on the dashboard");
    expect(replyText(onDashboard("verified"))).toBe("Approved on the dashboard");
    expect(replyText(onDashboard("rejected"))).toBe("Rejected on the dashboard");
    expect(replyText(onDashboard("deferred"))).toBe("Postponed on the dashboard");
  });

  it("no longer counts as waiting", () => {
    const waiting = onDashboard("proposed");
    expect(awaitsReply(waiting, waiting.sent_ts + 60)).toBe(true);
    expect(awaitsReply(onDashboard("approved"), waiting.sent_ts + 60)).toBe(false);
  });

  it("leaves an operator's instruction open: only the operator can say it is done", () => {
    const instruction = alertMessage(2, {
      reply_kind: "operator",
      recommendation_status: "approved",
    });
    expect(awaitsReply(instruction, instruction.sent_ts + 60)).toBe(true);
    expect(replyText(instruction)).toBe("No reply yet");
  });
});

describe("alertTypeName", () => {
  it("names each alert type in words", () => {
    expect(alertTypeName("left_running")).toBe("Machine left running");
    expect(alertTypeName("new_type")).toBe("new type");
  });
});
