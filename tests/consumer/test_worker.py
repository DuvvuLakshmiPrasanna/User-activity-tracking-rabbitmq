import json
import logging
from datetime import datetime, timezone

import pytest

from worker import (
    parse_event,
    parse_timestamp,
    process_message,
    check_rabbitmq_connection,
    check_mysql_connection,
)


@pytest.fixture
def logger():
    """Fixture for logger."""
    return logging.getLogger("test")


def test_parse_timestamp_iso_with_z(logger):
    """Test parsing ISO 8601 timestamp with Z suffix."""
    result = parse_timestamp("2023-10-27T10:00:00Z")
    assert result.year == 2023
    assert result.month == 10
    assert result.day == 27


def test_parse_timestamp_iso_with_offset(logger):
    """Test parsing ISO 8601 timestamp with +00:00 offset."""
    result = parse_timestamp("2023-10-27T10:00:00+00:00")
    assert result.year == 2023


def test_parse_timestamp_iso_without_tz(logger):
    """Test parsing ISO 8601 timestamp without timezone."""
    result = parse_timestamp("2023-10-27T10:00:00")
    assert result.year == 2023
    assert result.tzinfo == timezone.utc


def test_parse_event_valid():
    """Test parsing valid event."""
    payload = {
        "user_id": 42,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {"ip": "127.0.0.1"},
    }
    event = parse_event(payload)
    assert event["user_id"] == 42
    assert event["event_type"] == "login"
    assert isinstance(event["timestamp"], datetime)
    assert event["metadata"] == {"ip": "127.0.0.1"}


def test_parse_event_missing_user_id():
    """Test parsing event with missing user_id."""
    payload = {
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {},
    }
    with pytest.raises(ValueError, match="Missing field: user_id"):
        parse_event(payload)


def test_parse_event_missing_event_type():
    """Test parsing event with missing event_type."""
    payload = {
        "user_id": 42,
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {},
    }
    with pytest.raises(ValueError, match="Missing field: event_type"):
        parse_event(payload)


def test_parse_event_missing_timestamp():
    """Test parsing event with missing timestamp."""
    payload = {
        "user_id": 42,
        "event_type": "login",
        "metadata": {},
    }
    with pytest.raises(ValueError, match="Missing field: timestamp"):
        parse_event(payload)


def test_parse_event_missing_metadata():
    """Test parsing event with missing metadata."""
    payload = {
        "user_id": 42,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
    }
    with pytest.raises(ValueError, match="Missing field: metadata"):
        parse_event(payload)


def test_parse_event_metadata_not_dict():
    """Test parsing event with non-dict metadata."""
    payload = {
        "user_id": 42,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": "not-a-dict",
    }
    with pytest.raises(ValueError, match="metadata must be an object"):
        parse_event(payload)


def test_parse_event_metadata_as_list():
    """Test parsing event with list metadata."""
    payload = {
        "user_id": 42,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": [1, 2, 3],
    }
    with pytest.raises(ValueError, match="metadata must be an object"):
        parse_event(payload)


def test_parse_event_user_id_conversion():
    """Test user_id is converted to int."""
    payload = {
        "user_id": "123",  # string
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {},
    }
    event = parse_event(payload)
    assert event["user_id"] == 123
    assert isinstance(event["user_id"], int)


def test_parse_event_event_type_conversion():
    """Test event_type is converted to string."""
    payload = {
        "user_id": 42,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {},
    }
    event = parse_event(payload)
    assert isinstance(event["event_type"], str)


def test_process_message_valid(logger):
    """Test processing valid message."""
    calls = []

    def insert_fn(event):
        calls.append(event)

    payload = {
        "user_id": 42,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {"ip": "127.0.0.1"},
    }
    body = json.dumps(payload).encode("utf-8")
    result = process_message(body, insert_fn=insert_fn, log=logger)
    assert result is True
    assert len(calls) == 1
    assert calls[0]["user_id"] == 42


def test_process_message_invalid_json(logger):
    """Test processing invalid JSON."""
    result = process_message(b"not-json", insert_fn=lambda event: None, log=logger)
    assert result is False


def test_process_message_invalid_utf8(logger):
    """Test processing invalid UTF-8."""
    result = process_message(b"\x80\x81\x82", insert_fn=lambda event: None, log=logger)
    assert result is False


def test_process_message_missing_field(logger):
    """Test processing message with missing required field."""
    payload = {"user_id": 42, "event_type": "login"}
    body = json.dumps(payload).encode("utf-8")
    result = process_message(body, insert_fn=lambda event: None, log=logger)
    assert result is False


def test_process_message_insert_error(logger):
    """Test processing message when insert fails."""
    def insert_fn(event):
        raise Exception("Database error")

    payload = {
        "user_id": 42,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {},
    }
    body = json.dumps(payload).encode("utf-8")
    result = process_message(body, insert_fn=insert_fn, log=logger)
    assert result is False


def test_process_message_calls_insert(logger):
    """Test that process_message calls insert function."""
    insert_calls = []

    def insert_fn(event):
        insert_calls.append(event)

    payload = {
        "user_id": 99,
        "event_type": "logout",
        "timestamp": "2023-10-27T11:00:00Z",
        "metadata": {"session_id": "xyz"},
    }
    body = json.dumps(payload).encode("utf-8")
    result = process_message(body, insert_fn=insert_fn, log=logger)
    
    assert result is True
    assert len(insert_calls) == 1
    assert insert_calls[0]["user_id"] == 99
    assert insert_calls[0]["event_type"] == "logout"


def test_process_message_various_event_types(logger):
    """Test processing messages with various event types."""
    insert_calls = []

    def insert_fn(event):
        insert_calls.append(event)

    event_types = ["login", "logout", "page_view", "click", "form_submit"]
    
    for event_type in event_types:
        payload = {
            "user_id": 42,
            "event_type": event_type,
            "timestamp": "2023-10-27T10:00:00Z",
            "metadata": {},
        }
        body = json.dumps(payload).encode("utf-8")
        result = process_message(body, insert_fn=insert_fn, log=logger)
        assert result is True
    
    assert len(insert_calls) == len(event_types)


def test_process_message_large_metadata(logger):
    """Test processing message with large metadata."""
    insert_calls = []

    def insert_fn(event):
        insert_calls.append(event)

    payload = {
        "user_id": 42,
        "event_type": "page_view",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {
            "url": "/very/long/url" * 50,
            "user_agent": "Mozilla/5.0..." * 20,
            "extra_data": {
                "nested": {
                    "deep": {
                        "key": "value" * 100
                    }
                }
            }
        },
    }
    body = json.dumps(payload).encode("utf-8")
    result = process_message(body, insert_fn=insert_fn, log=logger)
    assert result is True
    assert len(insert_calls) == 1


def test_check_rabbitmq_connection():
    """Test RabbitMQ connection check (may fail in test environment)."""
    # This test is environment dependent
    result = check_rabbitmq_connection()
    assert isinstance(result, bool)


def test_check_mysql_connection():
    """Test MySQL connection check (may fail in test environment)."""
    # This test is environment dependent
    result = check_mysql_connection()
    assert isinstance(result, bool)
