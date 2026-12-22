import asyncio
import json
import os
import time
from datetime import datetime, timezone

from aiomqtt import Client, MqttError
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from src.services.demo import NAMES, sample
from src.core.config import settings
from src.core.logger import logger
from src.db.postgres import session_factory
from src.models.device import Device, DeviceData
from src.utils.parse import parse_reading, parse_topic, station_status

RECONNECT_MIN_S = 2
RECONNECT_MAX_S = 60
DB_ATTEMPTS = 3
HEARTBEAT_S = 20


class MQTTWorker:
    """
    Принимает сообщения устройств из MQTT и сохраняет в PostgreSQL.
    Переживает перезапуск брокера и базы: переподключается сам, сообщение при
    недоступной базе повторяет несколько раз.
    """

    def __init__(self):
        self.connected = False
        self._should_run = True

    async def start(self):
        heartbeat = asyncio.create_task(self._heartbeat())
        demo = asyncio.create_task(self._demos())
        delay = RECONNECT_MIN_S
        mqtt = settings.mqtt
        logger.info(f"MQTT worker: {mqtt.broker}:{mqtt.port}, топики {mqtt.topics}")
        try:
            while self._should_run:
                try:
                    async with Client(
                        hostname=mqtt.broker,
                        port=mqtt.port,
                        username=mqtt.username or None,
                        password=mqtt.password or None,
                        identifier=f"empolimer-worker-{os.getpid()}",
                    ) as client:
                        for topic in mqtt.topics:
                            await client.subscribe(topic, qos=1)
                        logger.info("Подключено к брокеру, подписки оформлены")
                        self.connected = True
                        delay = RECONNECT_MIN_S
                        async for message in client.messages:
                            ack = await self.process_message(message.topic.value, message.payload, message.retain)
                            if ack:
                                await client.publish(message.topic.value.rsplit("/", 1)[0] + "/ack", ack, qos=1)
                except MqttError as e:
                    logger.error(f"MQTT: {e}. Переподключение через {delay} с")
                finally:
                    self.connected = False
                await asyncio.sleep(delay)
                delay = min(delay * 2, RECONNECT_MAX_S)
        finally:
            heartbeat.cancel()
            demo.cancel()
            await asyncio.gather(demo, heartbeat, return_exceptions=True)

    def stop(self):
        self._should_run = False

    async def process_message(self, topic_name: str, raw: bytes, retained: bool = False):
        topic = parse_topic(topic_name)
        if topic is None:
            logger.warning(f"Неизвестный топик: {topic_name}")
            return
        try:
            if len(raw) > 16384:
                return
            payload = json.loads(raw)
            json.dumps(payload, allow_nan=False)
            if not isinstance(payload, dict):
                raise ValueError("ожидается JSON-объект")
        except (ValueError, RecursionError) as e:
            logger.warning(f"{topic_name}: не JSON ({e})")
            return

        for attempt in range(1, DB_ATTEMPTS + 1):
            try:
                return await self._save(topic.device, topic.kind, payload, retained)
            except SQLAlchemyError as e:
                logger.error(f"{topic_name}: ошибка базы ({e.__class__.__name__}), попытка {attempt}/{DB_ATTEMPTS}")
                await asyncio.sleep(attempt * 2)
        logger.error(f"{topic_name}: сообщение не сохранено")

    async def _demos(self):
        if os.getenv("DEMO_DEVICES", "").lower() != "true":
            return
        while self._should_run:
            for name in NAMES:
                try:
                    status, payload = sample(name, time.time())
                    await self._save(name, "data", payload, False, demo_status=status)
                except Exception as exc:
                    logger.error(f"Демо {name}: {type(exc).__name__}")
            await asyncio.sleep(61 - time.time() % 60)

    async def _save(self, name: str, kind: str, payload: dict, retained: bool, demo_status=None):
        now = datetime.now(timezone.utc)
        async with session_factory() as session:
            device = await self._device(session, name)
            if device is None:
                logger.warning(f"Устройство «{name}» не зарегистрировано - добавьте его в веб-интерфейсе")
                return

            previous = device.status or {}
            if demo_status:
                if not previous.get("demo") and (device.last_seen or previous):
                    # Only resume the legacy simulator after a prolonged silence.
                    if name != "virtual" or not device.last_seen or (now - device.last_seen).total_seconds() < 86400:
                        return
                device.status = {**demo_status, "demo": True, "received_at": now.isoformat()}
            elif previous.get("demo"):
                logger.warning(f"{name}: имя занято демонстрационным устройством")
                return

            if kind == "status":
                payload.pop("demo", None)
                if payload.get("kind") == "station" and payload.get("online") is not False:
                    device.status = {**station_status(payload), "received_at": now.isoformat()}
                elif payload.get("online") is False:
                    device.status = {**(device.status or {}), "online": False, "received_at": now.isoformat()}
                else:
                    device.status = {**(device.status or {}), **payload, "received_at": now.isoformat()}
                # Replaying retained status on worker startup is not a heartbeat.
                if not retained and payload.get("online") is not False:
                    device.last_seen = now
                await session.commit()
                logger.info(f"{name}: статус {'онлайн' if payload.get('online') is not False else 'офлайн'}")
                return

            reading = parse_reading(payload, now)
            if reading is None:
                await session.commit()
                logger.warning(f"{name}: в измерении нет правдоподобных значений")
                return
            device.last_seen = now
            if reading.message_id:
                device.status = {**(device.status or {}), "kind": "station", "online": True}
            inserted = await session.scalar(
                insert(DeviceData).values(
                    device_id=device.id,
                    timestamp=reading.timestamp,
                    temperature=reading.temperature,
                    humidity=reading.humidity,
                    battery=reading.battery, metrics=reading.metrics, message_id=reading.message_id,
                ).on_conflict_do_nothing().returning(DeviceData.id)
            )
            if reading.message_id and not inserted:
                # The previous worker stored only temperature/humidity before rollout.
                # Complete that precise reading on retry, never overwrite a confirmed row.
                await session.execute(update(DeviceData).where(
                    DeviceData.device_id == device.id, DeviceData.timestamp == reading.timestamp,
                    DeviceData.message_id.is_(None), DeviceData.metrics.is_(None),
                    DeviceData.temperature == reading.temperature, DeviceData.humidity == reading.humidity,
                    DeviceData.battery.is_(None),
                ).values(message_id=reading.message_id, metrics=reading.metrics))
            await session.commit()
            logger.info(f"{name}: {reading.timestamp:%Y-%m-%d %H:%M:%S%z} t={reading.temperature} h={reading.humidity}")

            if reading.message_id:
                saved = await session.scalar(select(DeviceData.id).where(
                    DeviceData.device_id == device.id, DeviceData.message_id == reading.message_id))
                if saved is not None:
                    return reading.message_id

    async def _device(self, session, name: str):
        if settings.auto_register:
            await session.execute(insert(Device).values(name=name).on_conflict_do_nothing(index_elements=["name"]))
        return await session.scalar(select(Device).where(Device.name == name))

    async def _heartbeat(self):
        """Файл для healthcheck контейнера: обновляется, пока есть связь с брокером."""
        while True:
            if self.connected:
                try:
                    with open(settings.heartbeat_file, "w") as f:
                        f.write(str(int(time.time())))
                except OSError:
                    pass
            await asyncio.sleep(HEARTBEAT_S)
