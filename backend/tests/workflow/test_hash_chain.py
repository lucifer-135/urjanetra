from sqlalchemy import Connection, select, update

from urjanetra.store.tables import event_log
from urjanetra.workflow.events import append_event, forget_events_from, verify_chain


def record(conn: Connection, ts_sim: int, note: str) -> int:
    return append_event(
        conn,
        entity_type="recommendation",
        entity_id=1,
        event_type="status_changed",
        ts_sim=ts_sim,
        actor_role="supervisor",
        actor_name="Supervisor",
        payload={"note": note},
        ts_wall=ts_sim,
    )


def test_hash_chain_shows_an_edited_record(conn: Connection) -> None:
    record(conn, 100, "proposed")
    middle = record(conn, 200, "approved")
    record(conn, 300, "in effect")
    intact = verify_chain(conn)

    conn.execute(
        update(event_log)
        .where(event_log.c.id == middle)
        .values(payload_json='{"note": "rejected"}')
    )

    assert intact is True
    assert verify_chain(conn) is False


def test_a_deleted_record_breaks_the_chain(conn: Connection) -> None:
    record(conn, 100, "proposed")
    middle = record(conn, 200, "approved")
    record(conn, 300, "in effect")

    conn.execute(event_log.delete().where(event_log.c.id == middle))

    assert verify_chain(conn) is False


def test_forgetting_the_future_keeps_the_chain(conn: Connection) -> None:
    # Events are not written in time order: evidence for 10:00 can be logged before a 09:00
    # decision, so going back to 09:30 removes rows from the middle of the log.
    record(conn, 100, "proposed")
    record(conn, 400, "evidence updated")
    kept = record(conn, 200, "approved")
    record(conn, 500, "in effect")

    forget_events_from(conn, 300)

    remaining = conn.execute(select(event_log.c.ts_sim).order_by(event_log.c.id)).scalars()
    assert list(remaining) == [100, 200]
    assert verify_chain(conn) is True
    assert record(conn, 300, "approved again") > kept
    assert verify_chain(conn) is True


def test_an_edit_before_the_branch_still_shows(conn: Connection) -> None:
    first = record(conn, 100, "proposed")
    record(conn, 400, "evidence updated")
    record(conn, 200, "approved")
    conn.execute(
        update(event_log).where(event_log.c.id == first).values(payload_json='{"note": "x"}')
    )

    forget_events_from(conn, 300)

    assert verify_chain(conn) is False
