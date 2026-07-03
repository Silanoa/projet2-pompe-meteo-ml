#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.control_agent import ControlAgent
from agents.prediction_agent import PredictionAgent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("orchestrator")

CONFIG_PATH = ROOT / "config" / "thingsboard_config.json"


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"Fichier manquant : {CONFIG_PATH}\n"
            "Copier config/thingsboard_config.example.json"
        )
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def fetch_local_humidity(cfg: dict) -> float | None:
    device_id = cfg.get("pump_device_id", "")
    user = cfg.get("tb_username", "")
    password = cfg.get("tb_password", "")
    if not (device_id and user and password):
        return None
    from agents.tb_rest import ThingsBoardRestClient

    rest = ThingsBoardRestClient(cfg["tb_host"], user, password)
    values = rest.get_latest_telemetry(device_id, ["humidity"])
    return values.get("humidity")


def send_pump_command(cfg: dict, pump_on: bool) -> None:
    device_id = cfg.get("pump_device_id", "")
    user = cfg.get("tb_username", "")
    password = cfg.get("tb_password", "")
    if not (device_id and user and password):
        log.debug("RPC ignore (pump_device_id, tb_username, tb_password)")
        return
    from agents.tb_rest import ThingsBoardRestClient

    rest = ThingsBoardRestClient(cfg["tb_host"], user, password)
    rest.rpc_oneway(device_id, "applyAutoState", pump_on)


def run_cycle(
    prediction_agent: PredictionAgent,
    control_agent: ControlAgent,
    mqtt_client,
    cfg: dict,
    row_index: int,
    dry_run: bool = False,
) -> int:
    df = prediction_agent.load_dataset()
    index = row_index % len(df)
    prediction = prediction_agent.predict_from_row_index(index)
    local_h = fetch_local_humidity(cfg)
    threshold = float(cfg.get("humidity_irrigation_threshold", 0.72))

    control_agent.apply_prediction(
        prediction,
        auto_enabled=cfg.get("auto_irrigation_enabled", True),
        local_humidity=local_h,
        humidity_threshold=threshold,
    )
    telemetry = control_agent.to_telemetry(prediction)
    telemetry["simRowIndex"] = index
    if local_h is not None:
        telemetry["localHumidity"] = local_h

    if mqtt_client:
        mqtt_client.publish_telemetry(telemetry)

    if (
        not dry_run
        and cfg.get("auto_irrigation_enabled", True)
        and not control_agent.state.manual_mode
    ):
        send_pump_command(cfg, control_agent.state.recommended_on)

    log.info("cycle %s %s", index, json.dumps(telemetry, ensure_ascii=False))
    return index + 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--cycles", type=int, default=0)
    parser.add_argument(
        "--start-row",
        type=int,
        default=None,
        help="Index de depart dans weather_clean.csv (ex: 1562 = sans pluie)",
    )
    args = parser.parse_args()

    cfg = load_config()
    prediction_agent = PredictionAgent()
    control_agent = ControlAgent()

    mqtt_client = None
    if not args.dry_run:
        from agents.tb_client import ThingsBoardMqttClient

        token = cfg.get("ml_agent_token", "")
        if not token or "VOTRE" in token or "TOKEN" in token:
            raise ValueError("ml_agent_token manquant dans thingsboard_config.json")
        mqtt_client = ThingsBoardMqttClient(
            cfg["tb_host"], token, cfg.get("tb_mqtt_port", 1883)
        )
        mqtt_client.connect()

    interval = cfg.get("prediction_interval_sec", 60)
    row_index = args.start_row if args.start_row is not None else int(
        cfg.get("sim_start_row_index", 0)
    )
    cycle = 0
    log.info(
        "Demarrage intervalle=%ss dry_run=%s start_row=%s",
        interval,
        args.dry_run,
        row_index,
    )

    try:
        while args.cycles == 0 or cycle < args.cycles:
            row_index = run_cycle(
                prediction_agent,
                control_agent,
                mqtt_client,
                cfg,
                row_index,
                dry_run=args.dry_run,
            )
            cycle += 1
            if args.cycles == 0 or cycle < args.cycles:
                time.sleep(interval)
    except KeyboardInterrupt:
        log.info("Arret")
    finally:
        if mqtt_client:
            mqtt_client.disconnect()


if __name__ == "__main__":
    main()
