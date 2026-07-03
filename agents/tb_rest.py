from __future__ import annotations

import logging
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)


class ThingsBoardRestClient:
    def __init__(self, host: str, username: str, password: str) -> None:
        self.base = f"https://{host}"
        self.username = username
        self.password = password
        self._jwt: str | None = None
        self._jwt_ts = 0.0

    def _login(self) -> str:
        if self._jwt and (time.time() - self._jwt_ts) < 3600:
            return self._jwt
        url = f"{self.base}/api/auth/login"
        resp = requests.post(
            url,
            json={"username": self.username, "password": self.password},
            timeout=15,
        )
        resp.raise_for_status()
        self._jwt = resp.json()["token"]
        self._jwt_ts = time.time()
        return self._jwt

    def _headers(self) -> dict[str, str]:
        return {"X-Authorization": f"Bearer {self._login()}"}

    def rpc_oneway(self, device_id: str, method: str, params: Any) -> None:
        url = f"{self.base}/api/plugins/rpc/oneway/{device_id}"
        resp = requests.post(
            url,
            headers=self._headers(),
            json={"method": method, "params": params},
            timeout=15,
        )
        resp.raise_for_status()
        logger.info("RPC %s(%s) -> %s", method, params, device_id)

    def get_latest_telemetry(
        self, device_id: str, keys: list[str]
    ) -> dict[str, float]:
        url = f"{self.base}/api/plugins/telemetry/DEVICE/{device_id}/values/timeseries"
        resp = requests.get(
            url,
            headers=self._headers(),
            params={"keys": ",".join(keys)},
            timeout=15,
        )
        if resp.status_code != 200:
            return {}
        data = resp.json()
        out: dict[str, float] = {}
        for key in keys:
            points = data.get(key) or []
            if points:
                out[key] = float(points[0]["value"])
        return out
