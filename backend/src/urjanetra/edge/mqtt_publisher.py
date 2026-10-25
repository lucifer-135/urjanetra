"""The gateway's MQTT transport: batches go to the broker with QoS 1 (ARCHITECTURE.md 6.2).

`publish` returns only once the broker has acknowledged the batch, so the gateway removes a batch
from its outbox only after that. While the broker is unreachable it raises `ConnectionError` at
once, and the batch stays in the outbox. paho-mqtt reconnects in the background.
"""

from urllib.parse import urlsplit

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

DEFAULT_PORT = 1883
# Short reconnect delays, so batches flow again within seconds of the broker coming back.
RECONNECT_MIN_S = 1
RECONNECT_MAX_S = 5
KEEPALIVE_S = 30


def mqtt_address(url: str) -> tuple[str, int]:
    """Host and port from an `mqtt://host[:port]` URL."""
    parts = urlsplit(url)
    if parts.scheme != "mqtt" or not parts.hostname:
        raise ValueError(f"expected an mqtt://host[:port] URL, got {url!r}")
    return parts.hostname, parts.port or DEFAULT_PORT


class MqttPublisher:
    def __init__(
        self, url: str, topic: str, client_id: str = "", ack_timeout_s: float = 1.0
    ) -> None:
        self._url = url
        self._topic = topic
        self._ack_timeout_s = ack_timeout_s
        host, port = mqtt_address(url)
        self._client = mqtt.Client(CallbackAPIVersion.VERSION2, client_id=client_id)
        self._client.reconnect_delay_set(RECONNECT_MIN_S, RECONNECT_MAX_S)
        self._client.connect_async(host, port, keepalive=KEEPALIVE_S)
        self._client.loop_start()

    def publish(self, payload: bytes) -> None:
        # Checked first: paho would otherwise queue the batch itself and send it later, beside
        # the copy still waiting in the outbox.
        if not self._client.is_connected():
            raise ConnectionError(f"Not connected to the MQTT broker at {self._url}.")
        info = self._client.publish(self._topic, payload, qos=1)
        try:
            info.wait_for_publish(timeout=self._ack_timeout_s)
        except (RuntimeError, ValueError) as error:
            raise ConnectionError(f"The MQTT broker did not take the batch: {error}") from error
        if not info.is_published():
            raise ConnectionError(
                f"The MQTT broker did not acknowledge the batch within {self._ack_timeout_s} s."
            )

    def close(self) -> None:
        self._client.disconnect()
        self._client.loop_stop()
