"""Minute samples for reserved demo ids. Never publish fake traffic to the broker."""
import math

NAMES = ("virtual", "demo-esp", "demo-station")


def sample(name: str, now: float) -> tuple[dict, dict]:
    minute = int(now // 60)
    phase = minute / 17 + NAMES.index(name) * 2
    wave = math.sin(phase)
    status = dict(interval=60, online=True, sensor=True)
    data = dict(ts=minute * 60, temp=round(22 + 1.8 * wave, 1),
                hum=round(51 + 6 * math.cos(phase), 1))
    if name != "demo-station":
        data.update(bat=round((6.7 if name == "virtual" else 3.9) + wave * .08, 2))
        if name != "virtual":
            status.update(rssi=-65 + round(5 * wave), board="esp32", sd=True, time=True)
    else:
        status.update(kind="station", camera=True, light_driver=True, light=True, color="Белый", brightness_pct=65,
                      fw="demo", journal_ok=True, queue=0, fps=10, free_gib=21)
        data.update(kind="station", message_id=f"{minute:032x}", co2=round(540 + wave * 80),
                    co=0, tvoc=4, hcho=2, pm03=2, pm1=3, pm25=4, pm10=5, aqi=1,
                    battery_pct=92, external_power=True, camera=True, light=True, brightness_pct=65,
                    activity_pct=round(4 + 3 * math.sin(phase * 2), 1), objects=5)
    return status, data
