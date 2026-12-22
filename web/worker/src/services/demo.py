"""Minute samples for reserved virtual profiles. No MQTT traffic or state files."""
import math
from random import Random

NAMES = ("virtual", "demo-esp", "demo-station")


def _drift(name: str, channel: str, minute: int, period: int) -> float:
    """Smooth independent fluctuations, stable across restarts and replicas."""
    block, offset = divmod(minute, period)
    u = offset / period
    weight = u * u * (3 - 2 * u)
    left, right = (Random(f"{name}/{channel}/{i}").uniform(-1, 1)
                   for i in (block, block + 1))
    return left + (right - left) * weight


def sample(name: str, now: float) -> tuple[dict, dict]:
    minute = int(now // 60)
    profile = NAMES.index(name)
    # Moscow local time, same timezone as the worker.
    day, local = divmod(minute + 180, 1440)
    hour = local / 60
    weekend = (day + 3) % 7 >= 5
    noise = Random(f"{name}/{minute}")
    sun = math.cos(math.tau * (hour - (14.2, 15.6, 14.8)[profile]) / 24)
    # Lessons build up CO2 gradually. Airing between them shortens the decay.
    occupied = 0.0
    for start in (8.5, 9.5, 10.5, 11.5, 13, 14, 15):
        elapsed = hour - start
        if elapsed > 0:
            occupied += (1 - math.exp(-min(elapsed, .75) / .42)) * math.exp(-max(elapsed - .75, 0) / .29)
    if weekend:
        occupied *= .12

    room = _drift("room", "weather", minute, 240)
    temp = ((21.6, 22.4, 23.1)[profile] + (1.1, .72, .58)[profile] * sun
            + .45 * room + .48 * occupied + .28 * _drift(name, "heat", minute, 29)
            + noise.gauss(0, .036))
    hum = ((47, 43, 52)[profile] - 1.65 * (temp - 22) + 2.4 * occupied
           + 2 * _drift("room", "humidity", minute, 185)
           + .8 * _drift(name, "moisture", minute, 16) + noise.gauss(0, .13))
    status = dict(interval=60, online=True, sensor=True)
    data = dict(ts=minute * 60, temp=round(temp, 1), hum=round(hum, 1))
    if name != "demo-station":
        voltage = (6.68, 3.91)[profile] + .025 * _drift(name, "voltage", minute, 230)
        data.update(bat=round(voltage + noise.gauss(0, .005), 2))
        if name == "demo-esp":
            signal = -61 + 5 * _drift(name, "signal", minute, 9) + noise.gauss(0, 1.4)
            status.update(rssi=round(signal), board="esp32", sd=True, time=True)
        return status, data

    co2 = (483 + 485 * occupied + 32 * room + 17 * _drift(name, "air", minute, 11)
           + noise.gauss(0, 4))
    dust = 4 + 3.6 * occupied + 2 * _drift(name, "dust", minute, 27) + noise.uniform(-.6, .6)
    activity = 1.6 + 9 * ((1 + _drift(name, "motion", minute, 7)) / 2) ** 2
    brightness = 65 if 8 <= hour < 18 else 20
    status.update(kind="station", camera=True, light_driver=True, light=True, color="Белый",
                  brightness_pct=brightness, journal_ok=True, queue=0,
                  fps=round(9.9 + noise.uniform(-.25, .1), 1), free_gib=21)
    data.update(kind="station", message_id=f"{minute:032x}", co2=round(co2), co=0,
                tvoc=round(11 + 16 * occupied + 4 * room + noise.gauss(0, 1)),
                hcho=round(3 + 2 * occupied + noise.uniform(-.6, .6)),
                pm03=round(.45 * dust), pm1=round(.73 * dust), pm25=round(dust),
                pm10=round(dust + noise.uniform(.8, 2.2)), aqi=1 if co2 < 800 else 2,
                battery_pct=100, external_power=True, camera=True, light=True,
                brightness_pct=brightness, activity_pct=round(activity * noise.uniform(.74, 1.22), 1),
                objects=4 if _drift(name, "overlap", minute, 5) > .62 else 5)
    return status, data
