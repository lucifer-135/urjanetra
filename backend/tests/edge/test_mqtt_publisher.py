import pytest

from urjanetra.edge.mqtt_publisher import MqttPublisher, mqtt_address


def test_publish_without_a_broker_raises_connection_error(free_port: int) -> None:
    publisher = MqttPublisher(f"mqtt://127.0.0.1:{free_port}", "urjanetra/test/gw-1/readings")

    with pytest.raises(ConnectionError, match="MQTT broker"):
        publisher.publish(b"{}")
    publisher.close()


def test_mqtt_address_reads_host_and_port() -> None:
    assert mqtt_address("mqtt://mosquitto:1884") == ("mosquitto", 1884)
    assert mqtt_address("mqtt://mosquitto") == ("mosquitto", 1883)


def test_mqtt_address_needs_an_mqtt_url() -> None:
    with pytest.raises(ValueError, match="mqtt://"):
        mqtt_address("http://mosquitto:1883")
