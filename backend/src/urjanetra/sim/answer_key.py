"""Writes the simulator's answer key. Only sim/ writes it and only eval/ reads it (D02)."""

import json
from collections.abc import Sequence

from sqlalchemy import Connection, delete, insert

from urjanetra.domain.batch import TruthLabel
from urjanetra.store.tables import truth_label


def write_labels(conn: Connection, labels: Sequence[TruthLabel]) -> None:
    if not labels:
        return
    conn.execute(
        insert(truth_label),
        [
            {
                "kind": label.kind,
                "code": label.code,
                "channel_code": label.channel,
                "start_ts": label.start_ts,
                "end_ts": label.end_ts,
                "true_kwh": label.true_kwh,
                "detail_json": json.dumps(label.detail, sort_keys=True),
            }
            for label in labels
        ],
    )


def delete_labels_after(conn: Connection, ts: int) -> None:
    """Remove labels that reach past `ts`; Live mode writes them again as it simulates."""
    conn.execute(delete(truth_label).where(truth_label.c.end_ts > ts))
