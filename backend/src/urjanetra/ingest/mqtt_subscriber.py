"""Gateway batches from the MQTT broker, passed to the ingestion service (ARCHITECTURE.md 6.2).

The backend starts a subscriber when `MQTT_URL` is set. It keeps a persistent session, so the
broker holds QoS 1 batches for it while it is away or reconnecting; with the broker's persistence
on, that holds across a broker restart too. paho-mqtt acknowledges a batch after `on_message`
returns, which is after the batch has been stored.
"""

import logging
from collections.abc import Callable

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion
from paho.mqtt.properties import Properties
from paho.mqtt.reasoncodes import ReasonCode
from sqlalchemy import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from urjanetra.domain.batch import decode_batch
from urjanetra.edge.mqtt_publisher import (
    KEEPALIVE_S,
    RECONNECT_MAX_S,
    RECONNECT_MIN_S,
    mqtt_address,
)
from urjanetra.ingest.service import IngestResult, ingest

logger = logging.getLogger(__name__)

# urjanetra/{plant_id}/{gateway_id}/readings, from every plant and gateway.
READINGS_TOPIC = "urjanetra/+/+/readings"


def handle_message(conn: Connection, payload: bytes) -> IngestResult:
    """Ingest one gateway batch; raises `ValueError` for a payload that is not a valid batch."""
    return ingest(conn, decode_batch(payload))


class MqttSubscriber:
    def __init__(
        self,
        url: str,
        engine: Callable[[], Engine | None],
        client_id: str = "urjanetra-backend",
    ) -> None:
        # The engine is looked up for each batch, because Reset demo replaces the database.
        self._engine = engine
        self._host, self._port = mqtt_address(url)
        self._client = mqtt.Client(
            CallbackAPIVersion.VERSION2, client_id=client_id, clean_session=False
        )
        self._client.reconnect_delay_set(RECONNECT_MIN_S, RECONNECT_MAX_S)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message

    def start(self) -> None:
        self._client.connect_async(self._host, self._port, keepalive=KEEPALIVE_S)
        self._client.loop_start()

    def stop(self) -> None:
        self._client.disconnect()
        self._client.loop_stop()

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: object,
        flags: mqtt.ConnectFlags,
        reason_code: ReasonCode,
        properties: Properties | None,
    ) -> None:
        if reason_code.is_failure:
            logger.warning("The MQTT broker refused the connection: %s", reason_code)
            return
        client.subscribe(READINGS_TOPIC, qos=1)
        logger.info("Subscribed to %s", READINGS_TOPIC)

    def _on_message(self, client: mqtt.Client, userdata: object, message: mqtt.MQTTMessage) -> None:
        engine = self._engine()
        if engine is None:
            logger.error("No database is open; a batch from %s was dropped", message.topic)
            return
        try:
            with engine.begin() as conn:
                result = handle_message(conn, message.payload)
        except ValueError as error:
            # Acknowledged anyway: a batch that cannot be read would otherwise come back for ever.
            logger.error("Rejected a batch from %s: %s", message.topic, error)
            return
        except SQLAlchemyError as error:
            logger.error("Could not store a batch from %s: %s", message.topic, error)
            return
        logger.info(
            "Stored a batch from %s: %d new readings, %d already stored",
            message.topic,
            result.inserted,
            result.duplicates,
        )
