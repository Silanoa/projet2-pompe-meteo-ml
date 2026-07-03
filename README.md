# Projet 2 — Serre connectée + irrigation ML

## Principe

- **ESP32 (Wokwi)** : DHT22 mesure T/H de la serre, relais GPIO 26 commande la pompe.
- **Agent Python** : ML sur `weatherHistory.csv` (météo régionale), décide d'arroser.
- **ThingsBoard** : 2 appareils, 1 dashboard (`dashboard/irrigation_serre.json`).

**Arrosage** si pas de pluie prévue **et** humidité serre < 72 %.

## Marche rapide

```cmd
cd projet2-pompe-meteo-ml
pip install -r requirements.txt
jupyter notebook ml/pipeline_meteo_ml.ipynb
copy config\thingsboard_config.example.json config\thingsboard_config.json
copy wokwi\secrets.example.h wokwi\secrets.h
```

1. Créer appareils TB `serre-esp32` + `agent-ml` (EU)
2. Renseigner tokens + `pump_device_id` + compte tenant
3. Lancer Wokwi (`wokwi/`)
4. `python agents\orchestrator.py --cycles 10`
5. Importer `dashboard/irrigation_serre.json` (UUID dans `entityAliases` ou script `build_irrigation_dashboard.py`)

Guide complet : `readme/README_chapitre3.md` → Partie C.
