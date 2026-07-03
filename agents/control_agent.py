from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


@dataclass
class PumpState:
    recommended_on: bool = False
    manual_mode: bool = False
    last_reason: str = "init"


@dataclass
class ControlAgent:
    state: PumpState = field(default_factory=PumpState)

    def apply_prediction(
        self,
        prediction: dict,
        auto_enabled: bool = True,
        local_humidity: float | None = None,
        humidity_threshold: float = 0.72,
    ) -> PumpState:
        if self.state.manual_mode or not auto_enabled:
            return self.state

        h = local_humidity
        if h is not None and h > 1.0:
            h = h / 100.0

        no_rain = not prediction.get("will_rain", False)
        dry_enough = h is None or h < humidity_threshold
        self.state.recommended_on = no_rain and dry_enough

        if not no_rain:
            self.state.last_reason = "auto: arret (pluie prevue)"
        elif not dry_enough:
            self.state.last_reason = (
                f"auto: arret (humidite locale {h:.0%} >= seuil)"
            )
        else:
            self.state.last_reason = "auto: irrigation (sec + pas de pluie)"

        return self.state

    def to_telemetry(self, prediction: dict | None = None) -> dict:
        out = {
            "pumpRecommended": self.state.recommended_on,
            "agentManualMode": self.state.manual_mode,
            "pumpReason": self.state.last_reason,
        }
        if prediction:
            out["willRain"] = prediction["will_rain"]
            out["rainProbability"] = prediction["rain_probability"]
            cond = prediction.get("conditions") or {}
            if "Temperature (C)" in cond:
                out["regionalTemp"] = cond["Temperature (C)"]
            if "Humidity" in cond:
                out["regionalHumidity"] = cond["Humidity"]
        return out
