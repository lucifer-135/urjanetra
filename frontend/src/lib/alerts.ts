// Words for alert messages and their numbered replies (DESIGN.md section 8.8).
import type { AlertDto } from "../api/types";

export type ReplyKind = Exclude<AlertDto["reply_kind"], "none">;
export type ReplyCode = NonNullable<AlertDto["reply_code"]>;
export type MessageLanguage = AlertDto["language"];

export const REPLY_CODES: readonly ReplyCode[] = ["1", "2", "3"];

export const REPLY_LABELS: Record<ReplyKind, Record<ReplyCode, string>> = {
  approval: { "1": "Approve", "2": "Reject", "3": "Decide later" },
  operator: { "1": "Done", "2": "Cannot do it now", "3": "Need help" },
};

export const LANGUAGE_NAMES: Record<MessageLanguage, string> = { en: "English", hi: "Hindi" };

const ALERT_TYPE_NAMES: Record<string, string> = {
  basic_alarm_info: "Alarm for information",
  left_running: "Machine left running",
  recommendation_for_approval: "Recommendation for approval",
  plan_for_approval: "Melting plan for approval",
  work_instruction: "Work instruction",
  machine_health_warning: "Machine health warning",
  guardrail_drift: "Guardrail drift",
  power_factor_for_approval: "Power factor repair for approval",
  demand_warning: "Demand warning",
};

export function alertTypeName(type: string): string {
  return ALERT_TYPE_NAMES[type] ?? type.replaceAll("_", " ");
}

/** "1 Approve", or why the message has no reply. */
export function replyText(alert: AlertDto): string {
  if (alert.reply_kind === "none") return "For information";
  if (alert.reply_code === null) return "No reply yet";
  return `${alert.reply_code} ${REPLY_LABELS[alert.reply_kind][alert.reply_code]}`;
}
