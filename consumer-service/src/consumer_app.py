import logging
import threading
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from worker import EventConsumer, check_mysql_connection, check_rabbitmq_connection

logger = logging.getLogger("consumer_app")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="User Activity Consumer")

_stop_event: Optional[threading.Event] = None
_consumer: Optional[EventConsumer] = None
_thread: Optional[threading.Thread] = None


@app.on_event("startup")
def on_startup() -> None:
    """Initialize consumer on startup."""
    logger.info("Consumer service starting up")
    global _stop_event, _consumer, _thread
    _stop_event = threading.Event()
    _consumer = EventConsumer(_stop_event)
    _thread = threading.Thread(target=_consumer.run, name="consumer-thread", daemon=True)
    _thread.start()
    logger.info("Consumer service started successfully")


@app.on_event("shutdown")
def on_shutdown() -> None:
    """Handle graceful shutdown."""
    logger.info("Consumer service shutting down gracefully")
    if _consumer:
        _consumer.stop()
    if _thread:
        _thread.join(timeout=5)
    logger.info("Consumer service shutdown complete")


@app.get("/health")
def health() -> JSONResponse:
    rabbit_ok = check_rabbitmq_connection()
    mysql_ok = check_mysql_connection()
    if rabbit_ok and mysql_ok:
        return JSONResponse(status_code=200, content={"status": "ok"})
    logger.error("Health check failed. rabbitmq=%s mysql=%s", rabbit_ok, mysql_ok)
    raise HTTPException(status_code=503, detail="Dependencies unavailable")
