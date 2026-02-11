import json
import logging
import os
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict

import mysql.connector
import pika

logger = logging.getLogger("consumer")
logging.basicConfig(level=logging.INFO)


def _get_env(name: str, default: str) -> str:
    return os.getenv(name, default)


def _rabbitmq_params() -> pika.ConnectionParameters:
    host = _get_env("RABBITMQ_HOST", "rabbitmq")
    port = int(_get_env("RABBITMQ_PORT", "5672"))
    user = _get_env("RABBITMQ_USER", "guest")
    password = _get_env("RABBITMQ_PASSWORD", "guest")
    credentials = pika.PlainCredentials(user, password)
    return pika.ConnectionParameters(host=host, port=port, credentials=credentials, heartbeat=60)


def _queue_name() -> str:
    return _get_env("RABBITMQ_QUEUE", "user_activity_events")


def _db_config() -> Dict[str, Any]:
    return {
        "host": _get_env("MYSQL_HOST", "mysql"),
        "port": int(_get_env("MYSQL_PORT", "3306")),
        "user": _get_env("MYSQL_USER", "root"),
        "password": _get_env("MYSQL_PASSWORD", "root_password"),
        "database": _get_env("MYSQL_DB", "user_activity_db"),
        "connection_timeout": 5,
    }


def parse_timestamp(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_event(payload: Dict[str, Any]) -> Dict[str, Any]:
    for field in ("user_id", "event_type", "timestamp", "metadata"):
        if field not in payload:
            raise ValueError(f"Missing field: {field}")
    if not isinstance(payload["metadata"], dict):
        raise ValueError("metadata must be an object")

    return {
        "user_id": int(payload["user_id"]),
        "event_type": str(payload["event_type"]),
        "timestamp": parse_timestamp(str(payload["timestamp"])),
        "metadata": payload["metadata"],
    }


def insert_activity(event: Dict[str, Any]) -> None:
    config = _db_config()
    connection = mysql.connector.connect(**config)
    try:
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO user_activities (user_id, event_type, timestamp, metadata) VALUES (%s, %s, %s, %s)",
            (
                event["user_id"],
                event["event_type"],
                event["timestamp"].replace(tzinfo=None),
                json.dumps(event["metadata"]),
            ),
        )
        connection.commit()
    finally:
        connection.close()


def process_message(body: bytes, insert_fn=insert_activity, log: logging.Logger = logger) -> bool:
    try:
        payload = json.loads(body.decode("utf-8"))
        event = parse_event(payload)
        insert_fn(event)
        return True
    except Exception:
        log.exception("Failed to process message")
        return False


def check_rabbitmq_connection() -> bool:
    try:
        connection = pika.BlockingConnection(_rabbitmq_params())
        connection.close()
        return True
    except Exception:
        return False


def check_mysql_connection() -> bool:
    try:
        connection = mysql.connector.connect(**_db_config())
        connection.close()
        return True
    except Exception:
        return False


class EventConsumer:
    def __init__(self, stop_event: threading.Event):
        self._stop_event = stop_event
        self._connection = None

    def run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._connection = pika.BlockingConnection(_rabbitmq_params())
                channel = self._connection.channel()
                queue = _queue_name()
                channel.queue_declare(queue=queue, durable=True)
                channel.basic_qos(prefetch_count=10)

                for method, properties, body in channel.consume(queue, inactivity_timeout=1):
                    if self._stop_event.is_set():
                        break
                    if method is None:
                        continue
                    process_message(body)
                    channel.basic_ack(delivery_tag=method.delivery_tag)

                channel.close()
                self._connection.close()
            except Exception:
                logger.exception("Consumer encountered an error. Retrying soon.")
                time.sleep(3)

    def stop(self) -> None:
        self._stop_event.set()
        if self._connection and self._connection.is_open:
            try:
                self._connection.close()
            except Exception:
                logger.exception("Failed to close RabbitMQ connection")
