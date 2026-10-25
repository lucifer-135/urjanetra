from pathlib import Path

from urjanetra.domain.batch import IngestBatch, PowerReading, decode_batch
from urjanetra.edge.outbox import Outbox


def batch_at(ts: int, kw: float = 22.0) -> IngestBatch:
    return IngestBatch(readings=(PowerReading("AIR", ts, kw),))


def test_outbox_returns_batches_oldest_first(tmp_path: Path) -> None:
    outbox = Outbox(tmp_path / "outbox.sqlite")
    ids = [outbox.append(batch_at(ts)) for ts in (60, 120, 180)]

    items = outbox.oldest(2)

    assert [item.id for item in items] == ids[:2]
    assert [decode_batch(item.payload) for item in items] == [batch_at(60), batch_at(120)]
    outbox.close()


def test_outbox_removes_only_the_given_batches(tmp_path: Path) -> None:
    outbox = Outbox(tmp_path / "outbox.sqlite")
    first, second, third = (outbox.append(batch_at(ts)) for ts in (60, 120, 180))

    outbox.remove([first, third])

    assert [item.id for item in outbox.oldest(10)] == [second]
    outbox.close()


def test_outbox_keeps_batches_across_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "outbox.sqlite"
    outbox = Outbox(path)
    outbox.append(batch_at(60))
    outbox.close()

    reopened = Outbox(path)

    assert [decode_batch(item.payload) for item in reopened.oldest(10)] == [batch_at(60)]
    reopened.close()
