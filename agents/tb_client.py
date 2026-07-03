"""Client MQTT ThingsBoard — telemetrie depuis l'agent Python."""

from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any

import paho.mqtt.client as mqtt

logger = logging.getLogger(__name__)


class ThingsBoardMqttClient:
    def __init__(self, host: str, token: str, port: int = 1883) -> None:
        self.host = host
        self.port = port
        self.token = token
        client_id = f"agent-{uuid.uuid4().hex[:8]}"
        self._client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
        )
        self._client.username_pw_set(token)

    def connect(self, retries: int = 5) -> None:
        for attempt in range(1, retries + 1):
            try:
                self._client.connect(self.host, self.port, keepalive=60)
                self._client.loop_start()
                time.sleep(0.3)
                return
            except OSError as exc:
                logger.warning("MQTT %s/%s : %s", attempt, retries, exc)
                time.sleep(2)
        raise ConnectionError(f"Broker injoignable : {self.host}:{self.port}")

    def disconnect(self) -> None:
        self._client.loop_stop()
        self._client.disconnect()

    def publish_telemetry(self, payload: dict[str, Any]) -> None:
        topic = "v1/devices/me/telemetry"
        msg = json.dumps(payload, ensure_ascii=False)
        info = self._client.publish(topic, msg, qos=1)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"Publication MQTT echouee (rc={info.rc})")
        logger.debug("MQTT %s : %s", topic, msg)
