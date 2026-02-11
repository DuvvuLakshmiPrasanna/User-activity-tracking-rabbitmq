import logging
import os
from datetime import datetime
from typing import Any, Dict

import pika
from fastapi import FastAPI, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field

logger = logging.getLogger("producer")
logging.basicConfig(level=logging.INFO)


def _get_env(name: str, default: str) -> str:
    value = os.getenv(name, default)
    return value


class UserActivityEvent(BaseModel):
    user_id: int = Field(..., ge=1)
    event_type: str = Field(..., min_length=1, max_length=50)
    timestamp: datetime
    metadata: Dict[str, Any] = Field(...)


app = FastAPI(title="User Activity Producer")

@app.on_event("startup")
def startup_event() -> None:
    """Handle startup logging."""
    logger.info("Producer service starting up")


@app.on_event("shutdown")
def shutdown_event() -> None:
    """Handle graceful shutdown."""
    logger.info("Producer shutting down gracefully")
    logger.info("Producer service shutdown complete")


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": exc.errors()})


def _rabbitmq_params() -> pika.ConnectionParameters:
    host = _get_env("RABBITMQ_HOST", "rabbitmq")
    port = int(_get_env("RABBITMQ_PORT", "5672"))
    user = _get_env("RABBITMQ_USER", "guest")
    password = _get_env("RABBITMQ_PASSWORD", "guest")
    credentials = pika.PlainCredentials(user, password)
    return pika.ConnectionParameters(host=host, port=port, credentials=credentials, heartbeat=60)


def _queue_name() -> str:
    return _get_env("RABBITMQ_QUEUE", "user_activity_events")


def publish_event(event: UserActivityEvent) -> None:
    params = _rabbitmq_params()
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    queue = _queue_name()
    channel.queue_declare(queue=queue, durable=True)
    channel.basic_publish(
        exchange="",
        routing_key=queue,
        body=event.model_dump_json(),
        properties=pika.BasicProperties(delivery_mode=2),
    )
    connection.close()


@app.get("/health")
def health() -> JSONResponse:
    try:
        connection = pika.BlockingConnection(_rabbitmq_params())
        connection.close()
        return JSONResponse(status_code=200, content={"status": "ok"})
    except Exception as exc:
        logger.exception("Health check failed")
        raise HTTPException(status_code=503, detail="RabbitMQ unavailable") from exc


@app.post("/api/v1/events/track")
def track_event(event: UserActivityEvent) -> JSONResponse:
    try:
        publish_event(event)
    except Exception as exc:
        logger.exception("Failed to publish event")
        raise HTTPException(status_code=503, detail="Failed to publish event") from exc

    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={"status": "accepted", "queued_at": datetime.utcnow().isoformat() + "Z"},
    )
