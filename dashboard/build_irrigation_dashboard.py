#!/usr/bin/env python3
"""Genere irrigation_serre.json — clone stationmeteo.json."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from pathlib import Path
from urllib.request import urlopen

SERRE_ID = "90db9120-763c-11f1-b65a-35ba357c307b"
AGENT_ID = "c50c9ed0-763c-11f1-a6bc-271c9fe4b5ff"

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_PATH = ROOT / "stationmeteo.json"
TB_RAW = (
    "https://raw.githubusercontent.com/thingsboard/thingsboard/"
    "release-4.0/application/src/main/data/json/system/widget_types"
)


def fetch_default_config(widget_file: str) -> dict:
    data = json.loads(urlopen(f"{TB_RAW}/{widget_file}", timeout=30).read().decode())
    return json.loads(data["descriptor"]["defaultConfig"])


SWITCH_CONTROL_DEFAULT = fetch_default_config("switch_control.json")


def load_templates() -> dict[str, dict]:
    data = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for w in data["configuration"]["widgets"].values():
        fqn = w["typeFullFqn"]
        if fqn not in out:
            out[fqn] = w
    return out


def clone_widget(templates: dict[str, dict], fqn: str) -> dict:
    return deepcopy(templates[fqn])


def device_ds(device_id: str) -> dict:
    return {
        "type": "device",
        "name": "",
        "deviceId": device_id,
        "dataKeys": [],
        "alarmFilterConfig": {"statusList": ["ACTIVE"]},
    }


def set_device(widget: dict, device_id: str) -> None:
    for ds in widget["config"].get("datasources", []):
        ds["type"] = "device"
        ds["deviceId"] = device_id
        ds.pop("entityAliasId", None)
        if "name" not in ds:
            ds["name"] = ""


def strip_risky_config(cfg: dict) -> None:
    """Evite visualSettings sur import TB Cloud 4.x."""
    cfg.pop("configMode", None)


def value_card(
    templates: dict[str, dict],
    device_id: str,
    key: str,
    label: str,
    *,
    units: str = "",
    decimals: int = 1,
    icon: str = "thermostat",
    icon_color: str = "#5469FF",
    bg: str = "#ffffff",
    no_data: str = "",
) -> dict:
    w = clone_widget(templates, "system.cards.value_card")
    set_device(w, device_id)
    dk = w["config"]["datasources"][0]["dataKeys"][0]
    dk["name"] = key
    dk["label"] = label
    dk["color"] = icon_color
    dk.pop("usePostProcessing", None)
    dk.pop("postFuncBody", None)

    cfg = w["config"]
    cfg["units"] = units
    cfg["decimals"] = decimals
    cfg["noDataDisplayMessage"] = no_data
    cfg["settings"]["icon"] = icon
    cfg["settings"]["iconColor"] = {"type": "constant", "color": icon_color}
    cfg["settings"]["background"] = {
        "type": "color",
        "color": bg,
        "overlay": {"enabled": False, "color": "rgba(255,255,255,0.72)", "blur": 3},
    }
    cfg["title"] = label
    strip_risky_config(cfg)
    return w


def switch_control(device_id: str, title: str, settings: dict) -> dict:
    """Interrupteur classique ON/OFF (legacy TB, stable a l'import)."""
    cfg = deepcopy(SWITCH_CONTROL_DEFAULT)
    cfg["datasources"] = [device_ds(device_id)]
    cfg["title"] = title
    cfg["showTitle"] = True
    cfg["settings"].update(settings)
    strip_risky_config(cfg)
    return {
        "typeFullFqn": "system.control_widgets.switch_control",
        "type": "rpc",
        "sizeX": 6,
        "sizeY": 3,
        "config": cfg,
    }


def pump_switch(device_id: str) -> dict:
    """Pompe ON/OFF — bascule en mode manuel (bloque l'agent)."""
    return switch_control(
        device_id,
        "Pompe irrigation",
        {
            "title": "Pompe",
            "showOnOffLabels": True,
            "retrieveValueMethod": "timeseries",
            "valueKey": "pumpState",
            "getValueMethod": "getPumpState",
            "setValueMethod": "setPumpState",
            "parseValueFunction": (
                "return data === true || data === 1 || data === '1' || data === 'true';"
            ),
            "convertValueFunction": "return value;",
            "requestTimeout": 5000,
        },
    )


def agent_auto_switch(device_id: str) -> dict:
    """Agent ML : ON = automatique, OFF = manuel (sans toucher la pompe)."""
    return switch_control(
        device_id,
        "Agent automatique",
        {
            "title": "Agent ML",
            "showOnOffLabels": True,
            "retrieveValueMethod": "timeseries",
            "valueKey": "manualMode",
            "getValueMethod": "getPumpState",
            "setValueMethod": "setAgentAuto",
            "parseValueFunction": (
                "return !(data === true || data === 1 || data === '1' || data === 'true');"
            ),
            "convertValueFunction": "return value;",
            "requestTimeout": 5000,
            "initialValue": True,
        },
    )


def serre_map(templates: dict[str, dict], device_id: str) -> dict:
    w = clone_widget(templates, "system.map")
    w["config"]["title"] = "Serre — Dakar"
    w["config"]["datasources"] = []
    marker = w["config"]["settings"]["markers"][0]
    marker["dsDeviceId"] = device_id
    marker["tooltip"]["pattern"] = (
        "<b>${entityName}</b><br/>"
        "<b>T:</b> ${temperature} °C · <b>H:</b> ${humidity} %<br/>"
        "<b>Pompe:</b> ${pumpState} · <b>Manuel:</b> ${manualMode}"
    )
    marker["markerIcon"]["icon"] = "mdi:greenhouse"
    strip_risky_config(w["config"])
    return w


def chart(
    templates: dict[str, dict],
    title: str,
    series: list[tuple[str, list[dict]]],
) -> dict:
    w = clone_widget(templates, "system.time_series_chart")
    w["config"]["title"] = title
    w["config"]["datasources"] = []
    tpl_ds = templates["system.time_series_chart"]["config"]["datasources"][0]
    for device_id, keys in series:
        ds = deepcopy(tpl_ds)
        ds["deviceId"] = device_id
        ds.pop("entityAliasId", None)
        ds["dataKeys"] = []
        for k in keys:
            tpl_key = deepcopy(tpl_ds["dataKeys"][0])
            tpl_key["name"] = k["name"]
            tpl_key["label"] = k.get("label", k["name"])
            tpl_key["color"] = k["color"]
            tpl_key["units"] = k.get("units", "")
            tpl_key["decimals"] = k.get("decimals", 1)
            tpl_key.pop("usePostProcessing", None)
            tpl_key.pop("postFuncBody", None)
            if k.get("step"):
                tpl_key["settings"]["type"] = "line"
                tpl_key["settings"]["lineSettings"]["step"] = True
                tpl_key["settings"]["lineSettings"]["stepType"] = "start"
            ds["dataKeys"].append(tpl_key)
        w["config"]["datasources"].append(ds)
    strip_risky_config(w["config"])
    return w


def table(
    templates: dict[str, dict],
    title: str,
    device_id: str,
    keys: list[dict],
) -> dict:
    w = clone_widget(templates, "system.cards.timeseries_table")
    set_device(w, device_id)
    w["config"]["title"] = title
    tpl_key = w["config"]["datasources"][0]["dataKeys"][0]
    w["config"]["datasources"][0]["dataKeys"] = []
    for k in keys:
        row = deepcopy(tpl_key)
        row["name"] = k["name"]
        row["label"] = k["label"]
        row["color"] = k["color"]
        row["units"] = k.get("units", "")
        row["decimals"] = k.get("decimals", 0)
        row.pop("usePostProcessing", None)
        row.pop("postFuncBody", None)
        w["config"]["datasources"][0]["dataKeys"].append(row)
    strip_risky_config(w["config"])
    return w


def build() -> dict:
    templates = load_templates()
    template_root = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))

    planned: list[tuple[dict, int, int, int, int]] = [
        (
            value_card(
                templates, SERRE_ID, "temperature", "Temperature",
                units="°C", decimals=1, icon="thermostat", icon_color="#E53935", bg="#fff5f5",
            ),
            6, 3, 0, 0,
        ),
        (
            value_card(
                templates, SERRE_ID, "humidity", "Humidite serre",
                units="%", decimals=1, icon="opacity", icon_color="#1E88E5", bg="#f0f7ff",
            ),
            6, 3, 0, 6,
        ),
        (
            value_card(
                templates, SERRE_ID, "pumpState", "Pompe (0=OFF 1=ON)",
                decimals=0, icon="water_drop", icon_color="#43A047", bg="#f1f8e9",
            ),
            6, 3, 0, 12,
        ),
        (
            value_card(
                templates, SERRE_ID, "manualMode", "Manuel (0=auto 1=manuel)",
                decimals=0, icon="smart_toy", icon_color="#FB8C00", bg="#fff8e1",
            ),
            6, 3, 0, 18,
        ),
        (
            value_card(
                templates, AGENT_ID, "willRain", "Pluie ML (0=non)",
                decimals=0, icon="grain", icon_color="#FF9800", bg="#fff8e1",
                no_data="Lancer orchestrator.py",
            ),
            6, 3, 3, 0,
        ),
        (
            value_card(
                templates, AGENT_ID, "pumpRecommended", "Irrigation reco",
                decimals=0, icon="water", icon_color="#00897B", bg="#e0f2f1",
                no_data="Lancer orchestrator.py",
            ),
            6, 3, 3, 6,
        ),
        (
            value_card(
                templates, AGENT_ID, "pumpReason", "Decision agent",
                decimals=0, icon="psychology", icon_color="#5E35B1", bg="#f3e5f5",
                no_data="Lancer orchestrator.py",
            ),
            12, 3, 3, 12,
        ),
        (agent_auto_switch(SERRE_ID), 6, 3, 6, 0),
        (pump_switch(SERRE_ID), 6, 3, 6, 6),
        (serre_map(templates, SERRE_ID), 12, 6, 6, 12),
        (
            chart(
                templates,
                "Serre — historique",
                [
                    (
                        SERRE_ID,
                        [
                            {"name": "temperature", "color": "#E53935", "units": "°C"},
                            {"name": "humidity", "color": "#1E88E5", "units": "%"},
                            {"name": "pumpState", "color": "#43A047", "step": True},
                        ],
                    ),
                ],
            ),
            24, 5, 12, 0,
        ),
        (
            chart(
                templates,
                "Agent ML",
                [
                    (
                        AGENT_ID,
                        [
                            {"name": "rainProbability", "color": "#FF9800"},
                            {"name": "localHumidity", "color": "#3949AB", "units": "%"},
                            {"name": "pumpRecommended", "color": "#00897B", "step": True},
                        ],
                    ),
                ],
            ),
            24, 5, 17, 0,
        ),
        (
            table(
                templates,
                "Journal serre",
                SERRE_ID,
                [
                    {"name": "temperature", "label": "T", "color": "#E53935", "units": "°C"},
                    {"name": "humidity", "label": "H", "color": "#1E88E5", "units": "%"},
                    {"name": "pumpState", "label": "Pompe", "color": "#43A047"},
                    {"name": "manualMode", "label": "Manuel", "color": "#FB8C00"},
                ],
            ),
            12, 4, 22, 0,
        ),
        (
            table(
                templates,
                "Journal agent",
                AGENT_ID,
                [
                    {"name": "pumpRecommended", "label": "Reco", "color": "#00897B"},
                    {"name": "pumpReason", "label": "Raison", "color": "#5E35B1"},
                ],
            ),
            12, 4, 22, 12,
        ),
    ]

    widgets: dict = {}
    layout: dict = {}
    for widget, sx, sy, row, col in planned:
        w_id = str(uuid.uuid4())
        widget = deepcopy(widget)
        widget["id"] = w_id
        widget["sizeX"] = sx
        widget["sizeY"] = sy
        widget["row"] = row
        widget["col"] = col
        widgets[w_id] = widget
        layout[w_id] = {"sizeX": sx, "sizeY": sy, "row": row, "col": col}

    cfg = deepcopy(template_root["configuration"])
    cfg["description"] = (
        f"Serre={SERRE_ID} agent={AGENT_ID}. "
        "Agent auto ON/OFF puis pompe manuelle. Carte via latitude/longitude Wokwi."
    )
    cfg["widgets"] = widgets
    cfg["entityAliases"] = {}
    cfg["filters"] = {}
    cfg["states"] = {
        "default": {
            "name": "Irrigation serre",
            "root": True,
            "layouts": {
                "main": {
                    "widgets": layout,
                    "gridSettings": {
                        "layoutType": "default",
                        "backgroundColor": "#eeeeee",
                        "columns": 24,
                        "margin": 16,
                        "outerMargin": True,
                        "backgroundSizeMode": "100%",
                    },
                }
            },
        }
    }
    cfg["timewindow"] = {
        "selectedTab": 0,
        "realtime": {"realtimeType": 0, "timewindowMs": 3600000},
        "aggregation": {"type": "NONE", "limit": 25000},
    }
    cfg["settings"] = {
        "stateControllerId": "entity",
        "showTitle": True,
        "showDashboardsSelect": True,
        "showEntitiesSelect": True,
        "showDashboardTimewindow": True,
        "showDashboardExport": True,
        "toolbarAlwaysOpen": True,
    }

    return {
        "title": "Irrigation serre",
        "name": "Irrigation serre",
        "image": None,
        "mobileHide": False,
        "mobileOrder": None,
        "configuration": cfg,
        "resources": [],
    }


def main() -> None:
    out = Path(__file__).resolve().parent / "irrigation_serre.json"
    out.write_text(json.dumps(build(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Ecrit : {out}")


if __name__ == "__main__":
    main()
