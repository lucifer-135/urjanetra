// Names for the generated API schema types. Screens import these, never schema.d.ts directly,
// so a renamed backend model changes one line here.
import type { components } from "./schema";

type Schemas = components["schemas"];

export type ErrorDto = Schemas["ErrorResponse"];

export type SimStatusDto = Schemas["SimStatus"];
export type ChapterDto = Schemas["Chapter"];

export type PlantDto = Schemas["PlantInfo"];
export type ChannelDto = Schemas["ChannelInfo"];
export type MotorDto = Schemas["MotorInfo"];
export type TariffSegmentDto = Schemas["TariffSegmentInfo"];
export type ShiftDto = Schemas["ShiftInfo"];
export type BreakDto = Schemas["BreakInfo"];

export type EnergySeriesResponseDto = Schemas["EnergySeriesResponse"];
export type EnergySeriesDto = Schemas["EnergySeries"];
export type HeatDto = Schemas["HeatInfo"];
export type DemandSummaryDto = Schemas["DemandSummaryInfo"];

export type ShiftKpiDto = Schemas["ShiftKpiRow"];
export type KpiSummaryDto = Schemas["KpiSummaryResponse"];
export type WasteEventDto = Schemas["WasteEventInfo"];

export type MachineHealthDto = Schemas["MachineHealthInfo"];
export type MotorHealthDayDto = Schemas["MotorHealthDay"];
export type MachineSeriesDto = Schemas["MachineSeries"];

export type RecommendationDto = Schemas["RecommendationInfo"];
export type RecommendationDetailDto = Schemas["RecommendationDetail"];
export type ConstraintReportDto = Schemas["ConstraintReportInfo"];
export type CheckResultDto = Schemas["CheckResultInfo"];
export type AuditEventDto = Schemas["AuditEvent"];
export type DecisionRequestDto = Schemas["DecisionRequest"];
export type DoneRequestDto = Schemas["DoneRequest"];

export type AlertDto = Schemas["AlertInfo"];
export type AlertReplyRequestDto = Schemas["AlertReplyRequest"];
export type AlertReplyResponseDto = Schemas["AlertReplyResponse"];

export type SchedulePlanDto = Schemas["SchedulePlanInfo"];
export type PlannedHeatDto = Schemas["PlannedHeatInfo"];
export type MarginDto = Schemas["MarginInfo"];
export type DemandResponseDto = Schemas["DemandResponseInfo"];
export type TariffOptionDto = Schemas["TariffOptionInfo"];
export type TariffComparisonDto = Schemas["TariffComparisonInfo"];
export type UpgradesDto = Schemas["UpgradesInfo"];
export type RetrofitDto = Schemas["RetrofitInfo"];
export type SolarOptionDto = Schemas["SolarOptionInfo"];
export type TariffSharesDto = Schemas["TariffShares"];

export type MvDayDto = Schemas["MvDayInfo"];
export type MvSummaryDto = Schemas["MvSummary"];
export type GuardrailDto = Schemas["GuardrailInfo"];
export type ModelQualityDto = Schemas["ModelQuality"];

export type CarbonReportDto = Schemas["CarbonReport"];
export type CarbonWeekDto = Schemas["CarbonWeekInfo"];
export type ProductCarbonDto = Schemas["ProductCarbonInfo"];
export type AuditChainDto = Schemas["AuditChain"];
