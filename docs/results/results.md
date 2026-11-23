# UrjaNetra results: targets R1–R7

Measured by `urjanetra eval` on the simulated story (scenario demo, seed 42, code version 0.1.0). 7 of 7 targets are met.

## Method

- The story is the simulated plant Demo Foundry A over 112 days (16 weeks): baseline learning in weeks 1–4, improvements in weeks 5–16.
- The counterfactual is the same plant with the same seed, no scripted events and no decisions. True avoided energy is the counterfactual's energy minus the story's.
- The simulator's answer key (true losses and events) is read only by the evaluation.
- Every value is a simulation result. None of it is measured at a real plant.

## Results

| ID | Ability tested | Value | Target | Result |
|---|---|---|---|---|
| R1 | Baseline model accuracy | 2.36 % CV(RMSE) | CV(RMSE) at most 10% and NMBE within ±2% on held-out days 22–28 | Met |
| R2 | Waste and fault detection | 0.17 false alerts per week | L1–L5 recommended in the first 3 working days of week 5 with estimates within ±25%; E4 found within 30 minutes, E1 within one shift, E3 within 14 days; at most 1 false alert per week in weeks 5–16 | Met |
| R3 | Early warning of motor faults | 16.00 days of warning before the alarm | E2 warning at least 7 days before the unrepaired alarm; healthy motors never below Watch | Met |
| R4 | Melting plans | 4.42 % of furnace energy in peak hours | every plan keeps every hard limit in replay; furnace energy in peak hours at most 12% over the planned days; each plan solved within 20 seconds | Met |
| R5 | Accuracy of verified savings | 1.34 % error | verified avoided energy on counted days in weeks 5–16 within ±5% of the counterfactual's | Met |
| R6 | Guardrail | 3.00 working days from rejects rising to Drifts | E5 marked Drifts within 5 working days of rejects rising; no savings counted on Drifts days; Holds again after the revert | Met |
| R7 | Headline result (calibration check) | 11.38 % below the adjusted baseline | plant SEC in weeks 13–16 at least 10% below the adjusted baseline, output at least 98% of plan, rejection rate within 0.5 points of baseline outside E5 | Met |

## Details

**R1 Baseline model accuracy**

- cv_rmse_pct: 2.36
- held_out_days: 7.00
- nmbe_pct: -0.65
- r2: 0.99

**R2 Waste and fault detection**

- L1_estimate_error_pct: -0.43
- L1_recommended: 1.00
- L2_estimate_error_pct: -4.17
- L2_recommended: 1.00
- L3_estimate_error_pct: -0.00
- L3_recommended: 1.00
- L4_estimate_error_pct: 0.82
- L4_recommended: 1.00
- L5_estimate_error_pct: -0.01
- L5_recommended: 1.00
- e1_hours: 0.42
- e3_days: 9.00
- e4_minutes: 10.00
- false_alerts: 2.00

**R3 Early warning of motor faults**

- alarm_day: 80.00
- first_warning_day: 64.00
- healthy_motor_days_below_watch: 0.00

**R4 Melting plans**

- days_above_12_pct: 3.00
- demand_limit_kw: 1187.00
- max_day_peak_share_pct: 14.34
- max_demand_kw: 1034.78
- max_solve_seconds: 5.50
- planned_days: 69.00
- plans_feasible: 1.00
- smallest_plan_margin: 0.00

**R5 Accuracy of verified savings**

- counted_days: 77.00
- true_avoided_kwh: 66753.64
- verified_kwh: 67645.82

**R6 Guardrail**

- drifts_days_counted: 0.00
- first_drifts_day: 81.00
- holds_again_day: 87.00
- rejects_rise_day: 79.00
- revert_day: 83.00

**R7 Headline result (calibration check)**

- baseline_reject_rate_pct: 3.90
- output_pct_of_plan: 100.00
- reject_rate_pct: 3.97
- verified_days: 27.00

## Notes

- R3 compares the warning with the day the worn bearing reaches the alarm level if it is not repaired (the scenario's alarm day). The counterfactual run has no events, so this day stands in for it.
- R4 is measured over the planned days together: furnace energy in peak hours divided by furnace energy on every day that ran on an approved melting plan. The highest single day is listed in the details.
- R7 follows from the assumed savings in the simulator's calibration, so it is a simulation result, not proof of savings at a real plant. A production date is verified at 06:00 the next day, so the last story day (112) is not verified and weeks 13–16 have 27 verified days.
