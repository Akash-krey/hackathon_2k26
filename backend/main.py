from __future__ import annotations

import math
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any

import mysql.connector
import numpy as np
import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from xgboost import XGBRegressor

app = FastAPI(title="NEXUS wind forecasting API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class ForecastRequest(BaseModel):
    latitude: float = Field(40.748, ge=-90, le=90)
    longitude: float = Field(-73.985, ge=-180, le=180)
    horizon_hours: int = Field(48, ge=24, le=48)
    turbine_capacity_mw: float = Field(2.0, gt=0, le=1000)
    cut_in_mps: float = Field(3.0, ge=0)
    rated_mps: float = Field(12.0, gt=0)
    cut_out_mps: float = Field(25.0, gt=0)


class SimulationSnapshotRequest(BaseModel):
    hour: int = Field(ge=0, le=23)
    wind_speed_mps: float = Field(ge=0, le=60)
    turbine_kw: float = Field(ge=0, le=10000)
    pump_kw: float = Field(ge=0, le=10000)
    wind_share_percent: float = Field(ge=0, le=100)
    grid_kw: float = Field(ge=0, le=10000)
    tank_level_percent: float = Field(ge=0, le=100)


def mysql_connection():
    try:
        return mysql.connector.connect(
            host=os.getenv("MYSQL_HOST", "127.0.0.1"),
            port=int(os.getenv("MYSQL_PORT", "3306")),
            user=os.getenv("MYSQL_USER", "root"),
            password=os.getenv("MYSQL_PASSWORD", ""),
            database=os.getenv("MYSQL_DATABASE", "nexus"),
            connection_timeout=5,
        )
    except mysql.connector.Error as exc:
        raise HTTPException(status_code=503, detail=f"MySQL is unavailable: {exc}") from exc


def open_meteo_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    try:
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Open-Meteo request failed: {exc}") from exc


def model_features(history: list[float], timestamp: datetime) -> list[float]:
    day_of_year = timestamp.timetuple().tm_yday
    return [
        history[-1],
        history[-24],
        history[-168],
        math.sin(2 * math.pi * timestamp.hour / 24),
        math.cos(2 * math.pi * timestamp.hour / 24),
        math.sin(2 * math.pi * day_of_year / 365.25),
        math.cos(2 * math.pi * day_of_year / 365.25),
    ]


def train_and_predict(history: list[float], history_times: list[datetime], start: datetime, horizon: int) -> list[float]:
    if len(history) < 200:
        raise HTTPException(status_code=502, detail="Open-Meteo returned too little historical wind data to train the model.")
    features = []
    targets = []
    for index in range(168, len(history)):
        features.append(model_features(history[:index], history_times[index]))
        targets.append(history[index])
    model = XGBRegressor(
        n_estimators=250,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.9,
        objective="reg:squarederror",
        n_jobs=2,
        random_state=42,
    )
    model.fit(np.asarray(features, dtype=np.float32), np.asarray(targets, dtype=np.float32))
    rolling = history[-168:]
    predictions = []
    for offset in range(horizon):
        timestamp = start + timedelta(hours=offset)
        prediction = float(model.predict(np.asarray([model_features(rolling, timestamp)], dtype=np.float32))[0])
        prediction = max(0.0, min(60.0, prediction))
        predictions.append(prediction)
        rolling.append(prediction)
    return predictions


def turbine_power_index(speed: float, cut_in: float, rated: float, cut_out: float) -> float:
    if speed < cut_in or speed >= cut_out:
        return 0.0
    if speed >= rated:
        return 100.0
    return min(100.0, max(0.0, 100 * ((speed - cut_in) / (rated - cut_in)) ** 3))


@app.post("/forecast-wind")
def forecast_wind(request: ForecastRequest):
    if not request.cut_in_mps < request.rated_mps < request.cut_out_mps:
        raise HTTPException(status_code=422, detail="Turbine speeds must satisfy cut-in < rated < cut-out.")

    end_date = (datetime.now(timezone.utc).date() - timedelta(days=5))
    start_date = end_date - timedelta(days=365)
    historical = open_meteo_json(
        "https://archive-api.open-meteo.com/v1/archive",
        {
            "latitude": request.latitude,
            "longitude": request.longitude,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "hourly": "wind_speed_10m",
            "wind_speed_unit": "ms",
            "timezone": "UTC",
        },
    )
    hourly = historical.get("hourly", {})
    speeds = hourly.get("wind_speed_10m", [])
    times = hourly.get("time", [])
    history = []
    history_times = []
    for timestamp, speed in zip(times, speeds):
        if speed is None or not math.isfinite(float(speed)):
            continue
        parsed_timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if parsed_timestamp.tzinfo is None:
            parsed_timestamp = parsed_timestamp.replace(tzinfo=timezone.utc)
        history_times.append(parsed_timestamp.astimezone(timezone.utc))
        history.append(float(speed))
    if len(history) < 200:
        raise HTTPException(status_code=502, detail="Open-Meteo historical data is incomplete; the wind model was not trained.")

    start_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    predictions = train_and_predict(history, history_times, start_hour, request.horizon_hours)
    connection = mysql_connection()
    rows = []
    try:
        cursor = connection.cursor()
        for offset, speed in enumerate(predictions):
            power_index = turbine_power_index(speed, request.cut_in_mps, request.rated_mps, request.cut_out_mps)
            rows.append(
                {
                    "ts": (start_hour + timedelta(hours=offset)).replace(tzinfo=None),
                    "wind_speed": round(speed, 3),
                    "wind_power_index": round(power_index, 2),
                    "clean_score": round(power_index, 2),
                    "available_mwh": round(request.turbine_capacity_mw * power_index / 100, 3),
                }
            )
        cursor.executemany(
            """
            INSERT INTO wind_forecast (ts, wind_speed, wind_power_index, clean_score)
            VALUES (%(ts)s, %(wind_speed)s, %(wind_power_index)s, %(clean_score)s)
            ON DUPLICATE KEY UPDATE
              wind_speed = VALUES(wind_speed),
              wind_power_index = VALUES(wind_power_index),
              clean_score = VALUES(clean_score)
            """,
            rows,
        )
        connection.commit()
        cursor.close()
    except mysql.connector.Error as exc:
        connection.rollback()
        raise HTTPException(status_code=503, detail=f"Unable to store wind forecast in MySQL: {exc}") from exc
    finally:
        connection.close()

    return {
        "source": "Open-Meteo Archive",
        "model_version": "XGBoost hourly wind v1",
        "forecast": [
            {**row, "ts": row["ts"].replace(tzinfo=timezone.utc).isoformat()}
            for row in rows
        ],
    }


@app.post("/simulation-snapshot")
def save_simulation_snapshot(snapshot: SimulationSnapshotRequest):
    connection = mysql_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO simulation_snapshots
              (hour, wind_speed_mps, turbine_kw, pump_kw, wind_share_percent, grid_kw, tank_level_percent)
            VALUES
              (%(hour)s, %(wind_speed_mps)s, %(turbine_kw)s, %(pump_kw)s,
               %(wind_share_percent)s, %(grid_kw)s, %(tank_level_percent)s)
            """,
            snapshot.model_dump(),
        )
        connection.commit()
        snapshot_id = cursor.lastrowid
    except mysql.connector.Error as exc:
        connection.rollback()
        raise HTTPException(status_code=503, detail=f"Unable to save simulation snapshot to MySQL: {exc}") from exc
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
    return {"saved": True, "id": snapshot_id}


@app.get("/recommendations")
def recommendations(
    demand_ml_per_day: float = Query(gt=0),
    pump_count: int = Query(ge=1, le=50),
    pump_capacity_ml_day: float = Query(gt=0),
    reservoir_capacity_ml: float = Query(gt=0),
    reservoir_level_ml: float = Query(ge=0),
    reserve_percent: float = Query(ge=0, lt=100),
    pressure_min_bar: float = Query(ge=0),
    pressure_max_bar: float = Query(gt=0),
    turbine_capacity_mw: float = Query(default=2, gt=0, le=1000),
):
    if reservoir_level_ml > reservoir_capacity_ml or pressure_max_bar <= pressure_min_bar:
        raise HTTPException(status_code=422, detail="Reservoir level or pressure limits are invalid.")
    reserve_ml = reservoir_capacity_ml * reserve_percent / 100
    if reservoir_level_ml < reserve_ml:
        raise HTTPException(status_code=422, detail="Current tank level is below the configured minimum reserve.")

    start_hour = (datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)).replace(tzinfo=None)
    connection = mysql_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT ts, wind_speed, wind_power_index, clean_score
            FROM wind_forecast
            WHERE ts >= %s AND ts < %s
            ORDER BY ts
            LIMIT 24
            """,
            (
                start_hour,
                start_hour + timedelta(hours=24),
            ),
        )
        forecast = cursor.fetchall()
        cursor.close()
    except mysql.connector.Error as exc:
        raise HTTPException(status_code=503, detail=f"Unable to read wind forecast from MySQL: {exc}") from exc
    finally:
        connection.close()

    if len(forecast) < 24:
        raise HTTPException(status_code=409, detail="A complete 24-hour wind forecast is required. Generate a forecast first.")

    hourly_demand = demand_ml_per_day / 24
    per_pump_hour = pump_capacity_ml_day / 24
    min_pumps = max(1, math.ceil(max(0.0, pressure_min_bar - 1) / 3.5 * pump_count))
    max_pumps = min(pump_count, math.floor((pressure_max_bar - 1) / 3.5 * pump_count))
    if max_pumps < min_pumps:
        raise HTTPException(status_code=422, detail="No pump count satisfies the configured pressure limits.")

    level = reservoir_level_ml
    high_wind_volume = 0.0
    grid_avoided = 0.0
    schedule = []
    remaining_required = max(0.0, demand_ml_per_day + reserve_ml - reservoir_level_ml)
    for index, row in enumerate(forecast):
        score = float(row["clean_score"])
        max_volume = max_pumps * per_pump_hour
        future_capacity = (len(forecast) - index - 1) * max_volume
        emergency_volume = max(0.0, reserve_ml + hourly_demand - level)
        must_pump_now = remaining_required > future_capacity + 1e-8
        pumps = max_pumps if score >= 60 or must_pump_now or emergency_volume > 1e-8 else 0
        tank_room = max(0.0, reservoir_capacity_ml - level + hourly_demand)
        if pumps:
            priority_volume = min(max_volume, remaining_required, tank_room) if score >= 60 else min(
                max_volume,
                max(0.0, remaining_required - future_capacity),
                tank_room,
            )
            volume = min(max_volume, tank_room, max(priority_volume, emergency_volume))
            if volume <= 1e-8:
                pumps = 0
                volume = 0.0
        else:
            volume = 0.0

        level += volume - hourly_demand
        remaining_required = max(0.0, remaining_required - volume)
        if level < reserve_ml - 1e-7 or level > reservoir_capacity_ml + 1e-7:
            raise HTTPException(
                status_code=409,
                detail="Forecast and tank limits cannot satisfy hourly demand while maintaining the minimum reserve.",
            )
        pressure = 1 + 3.5 * pumps / pump_count if pumps else 0.0
        if pumps and not pressure_min_bar - 1e-7 <= pressure <= pressure_max_bar + 1e-7:
            raise HTTPException(status_code=409, detail="Recommended pump dispatch violates the configured pressure limits.")
        if score >= 60:
            high_wind_volume += volume
        energy = volume * 0.42
        available_wind = turbine_capacity_mw * float(row["wind_power_index"]) / 100
        grid_avoided += min(energy, available_wind)
        schedule.append(
            {
                "ts": row["ts"].replace(tzinfo=timezone.utc).isoformat(),
                "pumps": pumps,
                "volume_ml": round(volume, 3),
                "clean_score": score,
                "tank_level_ml": round(level, 3),
                "pressure_bar": round(pressure, 2),
                "treatment_mwh": round(energy * 0.28, 3),
            }
        )

    pumped_volume = sum(slot["volume_ml"] for slot in schedule)
    if remaining_required > 1e-6 or level < reserve_ml - 1e-7:
        raise HTTPException(status_code=409, detail="Available pump capacity cannot maintain the required tank reserve over the forecast horizon.")
    return {
        "source": "MySQL wind_forecast",
        "high_wind_pumping_percent": round(100 * high_wind_volume / pumped_volume, 1) if pumped_volume else 0,
        "grid_energy_avoided_mwh": round(grid_avoided, 3),
        "schedule": schedule,
    }


PUMP_KWH_PER_M3 = 0.42


LEAK_RESERVOIR_ID = "R1"
LEAK_RESERVOIR_HEAD_M = 75.0
LEAK_JUNCTIONS = {
    "J1": {"demand_m3_s": 0.0015, "elevation_m": 25.0, "x": 100.0, "y": 100.0},
    "J2": {"demand_m3_s": 0.0015, "elevation_m": 25.0, "x": 240.0, "y": 100.0},
    "J3": {"demand_m3_s": 0.0015, "elevation_m": 25.0, "x": 380.0, "y": 100.0},
    "J4": {"demand_m3_s": 0.0015, "elevation_m": 25.0, "x": 100.0, "y": 250.0},
    "J5": {"demand_m3_s": 0.0015, "elevation_m": 25.0, "x": 240.0, "y": 250.0},
    "J6": {"demand_m3_s": 0.0015, "elevation_m": 25.0, "x": 380.0, "y": 250.0},
}
LEAK_PIPES = (
    ("P_R1_J1", "R1", "J1", 250.0),
    ("P_J1_J2", "J1", "J2", 140.0),
    ("P_J2_J3", "J2", "J3", 140.0),
    ("P_J1_J4", "J1", "J4", 150.0),
    ("P_J4_J5", "J4", "J5", 140.0),
    ("P_J5_J6", "J5", "J6", 140.0),
    ("P_J2_J5", "J2", "J5", 150.0),
    ("P_J3_J6", "J3", "J6", 150.0),
)
LEAK_PIPE_DIAMETER_M = 0.3
LEAK_PIPE_ROUGHNESS = 120.0
LEAK_PIPE_EXPONENT = 1.852
LEAK_MINIMUM_PRESSURE_M = 0.1
LEAK_REQUIRED_PRESSURE_M = 20.0
LEAK_SOLVER_TOLERANCE_M3_S = 1e-6
LEAK_DISCHARGE_COEFFICIENT = 0.75
GRAVITY_M_S2 = 9.80665


def _leak_discharge_m3_s(pressure_m: float, area_m2: float) -> float:
    return LEAK_DISCHARGE_COEFFICIENT * area_m2 * math.sqrt(2 * GRAVITY_M_S2 * max(pressure_m, 0.0))


def _pressure_dependent_demand_m3_s(base_demand_m3_s: float, pressure_m: float) -> float:
    if pressure_m <= LEAK_MINIMUM_PRESSURE_M:
        return 0.0
    fraction = min(
        1.0,
        (pressure_m - LEAK_MINIMUM_PRESSURE_M) / (LEAK_REQUIRED_PRESSURE_M - LEAK_MINIMUM_PRESSURE_M),
    )
    return base_demand_m3_s * math.sqrt(fraction)


def _solve_leak_network(
    leak_area: float,
    leak_node: str,
    leak_active: bool,
) -> tuple[dict[str, float], float]:
    junction_ids = tuple(LEAK_JUNCTIONS)
    node_indexes = {node_id: index for index, node_id in enumerate(junction_ids)}
    pipe_resistances = tuple(
        (
            start_node,
            end_node,
            10.67 * length_m
            / (LEAK_PIPE_ROUGHNESS**LEAK_PIPE_EXPONENT * LEAK_PIPE_DIAMETER_M**4.87),
        )
        for _, start_node, end_node, length_m in LEAK_PIPES
    )
    heads = np.full(len(junction_ids), LEAK_RESERVOIR_HEAD_M - 5.0, dtype=np.float64)

    def calculate_residual(candidate_heads: np.ndarray) -> np.ndarray:
        residual = np.zeros(len(junction_ids), dtype=np.float64)
        for start_node, end_node, resistance in pipe_resistances:
            start_head = (
                LEAK_RESERVOIR_HEAD_M
                if start_node == LEAK_RESERVOIR_ID
                else candidate_heads[node_indexes[start_node]]
            )
            end_head = (
                LEAK_RESERVOIR_HEAD_M
                if end_node == LEAK_RESERVOIR_ID
                else candidate_heads[node_indexes[end_node]]
            )
            head_difference = start_head - end_head
            flow_m3_s = (
                math.copysign(
                    (abs(head_difference) / resistance) ** (1.0 / LEAK_PIPE_EXPONENT),
                    head_difference,
                )
                if head_difference
                else 0.0
            )
            if start_node != LEAK_RESERVOIR_ID:
                residual[node_indexes[start_node]] += flow_m3_s
            if end_node != LEAK_RESERVOIR_ID:
                residual[node_indexes[end_node]] -= flow_m3_s

        for node_id, index in node_indexes.items():
            node = LEAK_JUNCTIONS[node_id]
            pressure_m = candidate_heads[index] - node["elevation_m"]
            residual[index] += _pressure_dependent_demand_m3_s(node["demand_m3_s"], pressure_m)
            if leak_active and node_id == leak_node:
                residual[index] += _leak_discharge_m3_s(pressure_m, leak_area)
        return residual

    for _ in range(60):
        residual = calculate_residual(heads)
        if np.linalg.norm(residual, ord=np.inf) <= LEAK_SOLVER_TOLERANCE_M3_S:
            break

        jacobian = np.empty((len(junction_ids), len(junction_ids)), dtype=np.float64)
        for column in range(len(junction_ids)):
            perturbed_above = heads.copy()
            perturbed_below = heads.copy()
            perturbed_above[column] += 1e-3
            perturbed_below[column] -= 1e-3
            jacobian[:, column] = (
                calculate_residual(perturbed_above) - calculate_residual(perturbed_below)
            ) / 2e-3

        try:
            direction = np.linalg.solve(jacobian, -residual)
        except np.linalg.LinAlgError as exc:
            raise HTTPException(status_code=500, detail="The synthetic hydraulic solver could not balance the network.") from exc

        direction_scale = max(1.0, float(np.max(np.abs(direction))) / 10.0)
        step = 1.0 / direction_scale
        current_norm = float(np.linalg.norm(residual))
        for _ in range(24):
            candidate = heads + step * direction
            if float(np.linalg.norm(calculate_residual(candidate))) < current_norm:
                heads = candidate
                break
            step *= 0.5
        else:
            if np.linalg.norm(residual, ord=np.inf) <= 1e-8:
                break
            raise HTTPException(status_code=500, detail="The synthetic hydraulic solver did not converge.")
    else:
        if np.linalg.norm(calculate_residual(heads), ord=np.inf) > LEAK_SOLVER_TOLERANCE_M3_S:
            raise HTTPException(status_code=500, detail="The synthetic hydraulic solver exceeded its iteration limit.")

    pressures = {
        node_id: float(heads[index] - LEAK_JUNCTIONS[node_id]["elevation_m"])
        for node_id, index in node_indexes.items()
    }
    leak_flow = _leak_discharge_m3_s(pressures[leak_node], leak_area) if leak_active else 0.0
    return pressures, leak_flow


def run_leak_simulation(leak_area: float, leak_node: str) -> dict[str, Any]:
    junction_ids = tuple(LEAK_JUNCTIONS)
    if leak_node not in junction_ids:
        raise HTTPException(status_code=422, detail=f"Unknown leak junction '{leak_node}'. Choose one of: {', '.join(junction_ids)}.")

    normal_pressure = {node_id: [] for node_id in junction_ids}
    leaking_pressure = {node_id: [] for node_id in junction_ids}
    leak_flow = []
    for hour in range(25):
        normal_snapshot, _ = _solve_leak_network(leak_area, leak_node, leak_active=False)
        leaking_snapshot, leak_flow_m3_s = _solve_leak_network(
            leak_area,
            leak_node,
            leak_active=hour >= 2,
        )
        for node_id in junction_ids:
            normal_pressure[node_id].append(normal_snapshot[node_id])
            leaking_pressure[node_id].append(leaking_snapshot[node_id])
        leak_flow.append(leak_flow_m3_s)

    hours = list(range(24))
    node_drops = {
        node_id: sum(
            normal_pressure[node_id][hour] - leaking_pressure[node_id][hour]
            for hour in hours
        ) / len(hours)
        for node_id in junction_ids
    }
    suspect_node = max(node_drops, key=node_drops.get)
    leak_volume_m3 = sum(
        (leak_flow[index] + leak_flow[index + 1]) * 0.5 * 3600
        for index in range(24)
    )
    nodes = [
        {
            "id": node_id,
            "x": LEAK_JUNCTIONS[node_id]["x"],
            "y": LEAK_JUNCTIONS[node_id]["y"],
            "drop": node_drops[node_id],
        }
        for node_id in junction_ids
    ]
    links = []
    coordinates = {
        LEAK_RESERVOIR_ID: (0.0, 175.0),
        **{
            node_id: (node["x"], node["y"])
            for node_id, node in LEAK_JUNCTIONS.items()
        },
    }
    for pipe_id, start_node, end_node, _ in LEAK_PIPES:
        x1, y1 = coordinates[start_node]
        x2, y2 = coordinates[end_node]
        links.append({"id": pipe_id, "x1": x1, "y1": y1, "x2": x2, "y2": y2})

    return {
        "source": "Hazen-Williams synthetic demonstration network",
        "units": {"pressure": "m", "leak_area": "m2", "leak_flow": "m3/day", "energy": "kWh/day"},
        "nodes": nodes,
        "links": links,
        "leak_node": leak_node,
        "suspect": {"id": suspect_node, "drop": node_drops[suspect_node]},
        "hours": hours,
        "normal_pressure": normal_pressure[suspect_node][:24],
        "leaking_pressure": leaking_pressure[suspect_node][:24],
        "m3_day": leak_volume_m3,
        "kwh_day": leak_volume_m3 * PUMP_KWH_PER_M3,
        "leak_area": leak_area,
    }


@app.get("/leak-visual")
def leak_visual(
    leak_area: float = Query(default=0.00001, gt=0, le=0.00005),
    leak_node: str = Query(default="J3", min_length=1, max_length=64),
):
    result = run_leak_simulation(leak_area, leak_node)
    try:
        connection = mysql_connection()
    except HTTPException as exc:
        result["persistence"] = {"saved": False, "error": str(exc.detail)}
        return result

    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO leak_alerts
              (leak_node, suspect_node, leak_area, m3_day, kwh_day, result_json)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                result["leak_node"],
                result["suspect"]["id"],
                result["leak_area"],
                result["m3_day"],
                result["kwh_day"],
                json.dumps(result),
            ),
        )
        connection.commit()
    except mysql.connector.Error as exc:
        connection.rollback()
        result["persistence"] = {
            "saved": False,
            "error": f"Unable to save leak result to MySQL leak_alerts: {exc}",
        }
    else:
        result["persistence"] = {"saved": True, "error": None}
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
    return result


@app.get("/leak-alerts")
def leak_alerts(limit: int = Query(default=10, ge=1, le=50)):
    try:
        connection = mysql_connection()
    except HTTPException as exc:
        return {"alerts": [], "available": False, "error": str(exc.detail)}

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT id, created_at, leak_node, suspect_node, leak_area, m3_day, kwh_day
            FROM leak_alerts
            ORDER BY created_at DESC, id DESC
            LIMIT %s
            """,
            (limit,),
        )
        rows = cursor.fetchall()
    except mysql.connector.Error as exc:
        return {
            "alerts": [],
            "available": False,
            "error": f"Unable to read MySQL leak_alerts: {exc}",
        }
    else:
        return {
            "alerts": [
                {
                    **row,
                    "created_at": row["created_at"].isoformat() if row["created_at"] else None,
                }
                for row in rows
            ],
            "available": True,
            "error": None,
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
