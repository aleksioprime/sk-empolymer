"""Разбор MQTT-сообщений устройств (форматы - docs/protocol.md)."""

import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,32}$")

# Границы правдоподобных значений: за ними - сбой датчика, а не погода.
LIMITS = {"temp": (-60.0, 100.0), "hum": (0.0, 100.0), "bat": (0.0, 30.0)}
MAX_CLOCK_AHEAD = timedelta(minutes=10)
MAX_AGE = timedelta(days=366)


@dataclass
class Topic:
    device: str
    kind: str  # data | status


@dataclass
class Reading:
    timestamp: datetime
    temperature: Optional[float]
    humidity: Optional[float]
    battery: Optional[float]
    metrics: dict | None = None
    message_id: str | None = None


def parse_topic(topic: str) -> Optional[Topic]:
    """<prefix>/<id>/data|status (prefix из config.json, обычно empolimer) и старый devices/<id>/air."""
    parts = topic.split("/")
    if len(parts) != 3 or not NAME_PATTERN.match(parts[1]):
        return None
    prefix, device, kind = parts
    if prefix == "devices":
        return Topic(device, "data") if kind == "air" else None
    if kind in ("data", "status"):
        return Topic(device, kind)
    return None


def _value(payload: dict, key: str) -> Optional[float]:
    if isinstance(payload.get(key), bool):
        return None
    try:
        value = float(payload.get(key))
    except (TypeError, ValueError, OverflowError):
        return None
    low, high = LIMITS[key]
    if math.isnan(value) or not low <= value <= high:
        return None
    return value


def parse_timestamp(payload: dict, now: datetime) -> datetime:
    """
    ts - unix-время (новые прошивки), datetime - ISO-строка (старые). Без времени,
    с явно неверным временем (часы устройства не установлены) - время приёма.
    """
    moment = None
    ts = payload.get("ts")
    if isinstance(ts, (int, float)) and not isinstance(ts, bool):
        try:
            moment = datetime.fromtimestamp(ts, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            moment = None
    elif isinstance(payload.get("datetime"), str):
        try:
            moment = datetime.fromisoformat(payload["datetime"])
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
        except ValueError:
            moment = None
    if moment is None or moment > now + MAX_CLOCK_AHEAD or moment < now - MAX_AGE:
        return now
    return moment


def parse_reading(payload: dict, now: datetime) -> Optional[Reading]:
    reading = Reading(
        timestamp=parse_timestamp(payload, now),
        temperature=_value(payload, "temp"),
        humidity=_value(payload, "hum"),
        battery=_value(payload, "bat"),
    )
    if payload.get("kind") == "station":
        message_id = payload.get("message_id")
        if not isinstance(message_id, str) or not re.fullmatch("[0-9a-f]{32}", message_id):
            return None
        reading.battery = None
        reading.message_id = message_id
        reading.metrics = station_metrics(payload)
        if reading.metrics:
            return reading
    if reading.temperature is None and reading.humidity is None:
        return None
    return reading


STATION_LIMITS = {
    "co2": (0, 100000), "co": (0, 100000), "tvoc": (0, 100000), "hcho": (0, 100000),
    "pm03": (0, 100000), "pm1": (0, 100000), "pm25": (0, 100000), "pm10": (0, 100000),
    "aqi": (1, 5), "battery_pct": (0, 100), "brightness_pct": (0, 100),
    "activity_pct": (0, 100), "objects": (0, 100000), "run_id": (1, 2**53),
    "sample_ts": (0, 10**11), "fps": (0, 1000), "free_gib": (0, 10**6),
}


def station_metrics(payload: dict) -> dict:
    result = {}
    for key, (low, high) in STATION_LIMITS.items():
        value = payload.get(key)
        if type(value) not in (int, float) or not low <= value <= high:
            continue
        if key in ("run_id", "objects", "aqi") and type(value) is not int:
            continue
        result[key] = value
    for key in ("external_power", "camera", "light"):
        if isinstance(payload.get(key), bool):
            result[key] = payload[key]
    return result


def station_status(payload: dict) -> dict:
    status = {"kind": "station", "online": payload.get("online") is True}
    for key in ("sensor", "camera", "journal_ok", "light_driver", "light"):
        status[key] = payload[key] if isinstance(payload.get(key), bool) else None
    for key in ("interval", "queue"):
        if type(payload.get(key)) is int and 0 <= payload[key] <= 100000:
            status[key] = payload[key]
    for key in ("fw", "color", "recording"):
        status[key] = payload[key][:40] if isinstance(payload.get(key), str) else None
    metrics = station_metrics(payload)
    for key in ("run_id", "brightness_pct", "fps", "free_gib"):
        status[key] = metrics.get(key)
    return status
