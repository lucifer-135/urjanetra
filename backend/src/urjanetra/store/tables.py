"""Database schema (ARCHITECTURE.md section 7). Timestamps are UTC Unix seconds."""

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    PrimaryKeyConstraint,
    String,
    Table,
    Text,
)

metadata = MetaData()

plant = Table(
    "plant",
    metadata,
    Column("id", String, primary_key=True),
    Column("name", String, nullable=False),
    Column("timezone", String, nullable=False),
    Column("config_json", Text, nullable=False),
)

channel = Table(
    "channel",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("code", String, nullable=False, unique=True),
    Column("name", String, nullable=False),
    Column("group_code", String, nullable=False),
    Column("rated_kw", Float),
    Column("is_derived", Boolean, nullable=False),
)

motor = Table(
    "motor",
    metadata,
    Column("id", String, primary_key=True),
    Column("channel_id", Integer, ForeignKey("channel.id"), nullable=False),
    Column("name", String, nullable=False),
    Column("warn_mm_s", Float, nullable=False),
    Column("alarm_mm_s", Float, nullable=False),
)

# Time-series tables use composite keys without SQLite's hidden rowid to stay compact.
reading_1min = Table(
    "reading_1min",
    metadata,
    Column("channel_id", Integer, ForeignKey("channel.id"), nullable=False),
    Column("ts", Integer, nullable=False),
    Column("kw", Float, nullable=False),
    # Reactive power; NULL for derived channels and meters that do not report it.
    Column("kvar", Float, nullable=True),
    PrimaryKeyConstraint("channel_id", "ts"),
    sqlite_with_rowid=False,
)

interval_15min = Table(
    "interval_15min",
    metadata,
    Column("channel_id", Integer, ForeignKey("channel.id"), nullable=False),
    Column("ts_start", Integer, nullable=False),
    Column("kwh", Float, nullable=False),
    Column("kw_avg", Float, nullable=False),
    Column("kw_max", Float, nullable=False),
    # Average reactive power over the minutes that report it; NULL when none do.
    Column("kvar_avg", Float, nullable=True),
    Column("tariff_slot", String, nullable=False),
    PrimaryKeyConstraint("channel_id", "ts_start"),
    sqlite_with_rowid=False,
)

motor_reading = Table(
    "motor_reading",
    metadata,
    Column("motor_id", String, ForeignKey("motor.id"), nullable=False),
    Column("ts", Integer, nullable=False),
    Column("vib_mm_s", Float, nullable=False),
    Column("temp_c", Float, nullable=False),
    PrimaryKeyConstraint("motor_id", "ts"),
    sqlite_with_rowid=False,
)

heat = Table(
    "heat",
    metadata,
    Column("id", String, primary_key=True),
    Column("furnace_code", String, nullable=False),
    Column("alloy", String, nullable=False),
    Column("charge_t", Float, nullable=False),
    Column("liquid_t", Float, nullable=False),
    Column("start_ts", Integer, nullable=False),
    Column("melt_min", Integer, nullable=False),
    Column("hold_min", Integer, nullable=False),
    Column("lid_open_min", Integer, nullable=False),
    Column("tap_ts", Integer, nullable=False),
    Column("kwh", Float, nullable=False),
    Column("tap_temp_c", Float, nullable=False),
    Column("scrap_grade", String, nullable=False),
)

# Shift C (22:00-06:00) is stored under the date on which it starts.
shift_production = Table(
    "shift_production",
    metadata,
    Column("date", String, nullable=False),
    Column("shift", String, nullable=False),
    Column("planned_t", Float, nullable=False),
    Column("liquid_t", Float, nullable=False),
    Column("good_castings_t", Float, nullable=False),
    Column("rejected_t", Float, nullable=False),
    Column("sg_share", Float, nullable=False),
    Column("ambient_c", Float, nullable=False),
    PrimaryKeyConstraint("date", "shift"),
)

shift_energy = Table(
    "shift_energy",
    metadata,
    Column("date", String, nullable=False),
    Column("shift", String, nullable=False),
    Column("group_code", String, nullable=False),
    Column("kwh", Float, nullable=False),
    Column("peak_kwh", Float, nullable=False),
    Column("solar_kwh", Float, nullable=False),
    Column("normal_kwh", Float, nullable=False),
    Column("cost_inr", Float, nullable=False),
    PrimaryKeyConstraint("date", "shift", "group_code"),
)

baseline_model = Table(
    "baseline_model",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("group_code", String, nullable=False),
    Column("trained_from", Integer, nullable=False),
    Column("trained_to", Integer, nullable=False),
    Column("coef_json", Text, nullable=False),
    Column("stats_json", Text, nullable=False),
)

waste_event = Table(
    "waste_event",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("rule_code", String, nullable=False),
    Column("channel_id", Integer, ForeignKey("channel.id")),
    Column("start_ts", Integer, nullable=False),
    Column("detected_ts", Integer, nullable=False),
    Column("end_ts", Integer),
    Column("kwh_per_day", Float, nullable=False),
    Column("inr_per_day", Float, nullable=False),
    Column("confidence", String, nullable=False),
    Column("evidence_json", Text, nullable=False),
)

motor_health = Table(
    "motor_health",
    metadata,
    Column("motor_id", String, ForeignKey("motor.id"), nullable=False),
    Column("date", String, nullable=False),
    Column("health_score", Float),
    Column("state", String, nullable=False),
    Column("days_to_alarm", Float),
    Column("evidence_json", Text, nullable=False),
    PrimaryKeyConstraint("motor_id", "date"),
)

recommendation = Table(
    "recommendation",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("action_code", String, nullable=False),
    Column("target", String),
    Column("source_type", String, nullable=False),
    Column("source_id", Integer),
    Column("approval_level", String, nullable=False),
    Column("expected_kwh_per_day", Float, nullable=False),
    Column("expected_inr_per_day", Float, nullable=False),
    Column("constraint_report_json", Text, nullable=False),
    Column("created_ts", Integer, nullable=False),
)

schedule_plan = Table(
    "schedule_plan",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("plan_date", String, nullable=False),
    # When the plan was made, so a Live branch can forget later plans.
    Column("created_ts", Integer, nullable=False),
    Column("solver_status", String, nullable=False),
    Column("habit_cost_inr", Float, nullable=False),
    Column("plan_cost_inr", Float, nullable=False),
    Column("peak_share", Float, nullable=False),
    Column("solar_share", Float, nullable=False),
    Column("margins_json", Text, nullable=False),
    Column("plan_json", Text, nullable=False),
)

alert = Table(
    "alert",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("type", String, nullable=False),
    Column("recommendation_id", Integer, ForeignKey("recommendation.id")),
    Column("waste_event_id", Integer, ForeignKey("waste_event.id")),
    Column("recipient_role", String, nullable=False),
    Column("language", String, nullable=False),
    Column("channel", String, nullable=False),
    Column("body", Text, nullable=False),
    Column("values_json", Text, nullable=False),
    Column("sent_ts", Integer, nullable=False),
    Column("reply_code", String),
    Column("reply_ts", Integer),
)

mv_day = Table(
    "mv_day",
    metadata,
    Column("date", String, nullable=False),
    Column("group_code", String, nullable=False),
    Column("adjusted_baseline_kwh", Float, nullable=False),
    Column("actual_kwh", Float, nullable=False),
    Column("avoided_kwh", Float, nullable=False),
    Column("energy_saving_inr", Float, nullable=False),
    Column("tod_saving_inr", Float, nullable=False),
    Column("kg_co2_avoided", Float, nullable=False),
    Column("counted", Boolean, nullable=False),
    PrimaryKeyConstraint("date", "group_code"),
)

guardrail_day = Table(
    "guardrail_day",
    metadata,
    Column("date", String, primary_key=True),
    Column("output_ratio", Float, nullable=False),
    Column("reject_rate", Float, nullable=False),
    Column("reject_reference", Float, nullable=False),
    Column("state", String, nullable=False),
    Column("reasons_json", Text, nullable=False),
)

# Append-only. The status of anything at time t is its latest event at or before t (D13).
event_log = Table(
    "event_log",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("ts_sim", Integer, nullable=False),
    Column("ts_wall", Integer, nullable=False),
    Column("entity_type", String, nullable=False),
    Column("entity_id", Integer, nullable=False),
    Column("event_type", String, nullable=False),
    Column("actor_role", String, nullable=False),
    Column("actor_name", String, nullable=False),
    Column("payload_json", Text, nullable=False),
    Column("prev_hash", String),
    Column("hash", String),
    Index("ix_event_log_entity", "entity_type", "entity_id", "ts_sim"),
)

sim_state = Table(
    "sim_state",
    metadata,
    Column("key", String, primary_key=True),
    Column("value", Text, nullable=False),
)

# The answer key: only sim/ writes it and only eval/ reads it (DECISIONS.md D02).
truth_label = Table(
    "truth_label",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("kind", String, nullable=False),
    Column("code", String, nullable=False),
    Column("channel_code", String),
    Column("start_ts", Integer, nullable=False),
    Column("end_ts", Integer, nullable=False),
    Column("true_kwh", Float, nullable=False),
    Column("detail_json", Text, nullable=False),
)
