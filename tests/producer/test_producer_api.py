from datetime import datetime
from fastapi.testclient import TestClient
import pytest

from main import app, UserActivityEvent


@pytest.fixture
def client():
    """Fixture for TestClient."""
    return TestClient(app)


def test_health_check(client):
    """Test health endpoint returns 200."""
    response = client.get("/health")
    assert response.status_code in [200, 503]  # 503 if RabbitMQ unavailable


def test_track_event_success(client, monkeypatch):
    """Test successful event tracking returns 202."""
    def fake_publish(event):
        return None

    monkeypatch.setattr("main.publish_event", fake_publish)
    payload = {
        "user_id": 123,
        "event_type": "page_view",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {"page_url": "/products/item-xyz", "session_id": "abc123"},
    }
    response = client.post("/api/v1/events/track", json=payload)
    assert response.status_code == 202
    assert response.json()["status"] == "accepted"
    assert "queued_at" in response.json()


def test_track_event_invalid_user_id(client):
    """Test missing user_id returns 400."""
    response = client.post("/api/v1/events/track", json={
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {}
    })
    assert response.status_code == 400


def test_track_event_invalid_user_id_type(client):
    """Test invalid user_id type returns 400."""
    response = client.post("/api/v1/events/track", json={
        "user_id": "not-an-int",
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {}
    })
    assert response.status_code == 400


def test_track_event_negative_user_id(client):
    """Test negative user_id returns 400."""
    response = client.post("/api/v1/events/track", json={
        "user_id": -1,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {}
    })
    assert response.status_code == 400


def test_track_event_missing_event_type(client):
    """Test missing event_type returns 400."""
    response = client.post("/api/v1/events/track", json={
        "user_id": 123,
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {}
    })
    assert response.status_code == 400


def test_track_event_empty_event_type(client):
    """Test empty event_type returns 400."""
    response = client.post("/api/v1/events/track", json={
        "user_id": 123,
        "event_type": "",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {}
    })
    assert response.status_code == 400


def test_track_event_event_type_too_long(client):
    """Test event_type exceeding max length returns 400."""
    response = client.post("/api/v1/events/track", json={
        "user_id": 123,
        "event_type": "a" * 51,  # max is 50
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {}
    })
    assert response.status_code == 400


def test_track_event_missing_timestamp(client):
    """Test missing timestamp returns 400."""
    response = client.post("/api/v1/events/track", json={
        "user_id": 123,
        "event_type": "login",
        "metadata": {}
    })
    assert response.status_code == 400


def test_track_event_invalid_timestamp_format(client):
    """Test invalid timestamp format returns 400."""
    response = client.post("/api/v1/events/track", json={
        "user_id": 123,
        "event_type": "login",
        "timestamp": "not-a-timestamp",
        "metadata": {}
    })
    assert response.status_code == 400


def test_track_event_missing_metadata(client):
    """Test missing metadata returns 400."""
    response = client.post("/api/v1/events/track", json={
        "user_id": 123,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z"
    })
    assert response.status_code == 400


def test_track_event_metadata_not_object(client, monkeypatch):
    """Test metadata as non-object returns 400."""
    def fake_publish(event):
        return None

    monkeypatch.setattr("main.publish_event", fake_publish)
    # Note: Pydantic will accept dict for metadata, but test invalid structure
    response = client.post("/api/v1/events/track", json={
        "user_id": 123,
        "event_type": "login",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": "not-an-object"
    })
    assert response.status_code == 400


def test_track_event_various_timestamps(client, monkeypatch):
    """Test various valid timestamp formats."""
    def fake_publish(event):
        return None

    monkeypatch.setattr("main.publish_event", fake_publish)
    
    timestamps = [
        "2023-10-27T10:00:00Z",
        "2023-10-27T10:00:00+00:00",
        "2023-10-27T10:00:00",
    ]
    
    for ts in timestamps:
        response = client.post("/api/v1/events/track", json={
            "user_id": 123,
            "event_type": "login",
            "timestamp": ts,
            "metadata": {}
        })
        assert response.status_code == 202, f"Failed for timestamp: {ts}"


def test_track_event_with_complex_metadata(client, monkeypatch):
    """Test event with complex nested metadata."""
    def fake_publish(event):
        return None

    monkeypatch.setattr("main.publish_event", fake_publish)
    
    payload = {
        "user_id": 123,
        "event_type": "page_view",
        "timestamp": "2023-10-27T10:00:00Z",
        "metadata": {
            "page_url": "/products/item-xyz",
            "session_id": "abc123",
            "nested": {
                "key1": "value1",
                "key2": [1, 2, 3],
                "key3": {"inner": "value"}
            }
        }
    }
    response = client.post("/api/v1/events/track", json=payload)
    assert response.status_code == 202


def test_track_event_model_validation():
    """Test UserActivityEvent model validation."""
    # Valid event
    event = UserActivityEvent(
        user_id=123,
        event_type="login",
        timestamp=datetime.fromisoformat("2023-10-27T10:00:00"),
        metadata={"key": "value"}
    )
    assert event.user_id == 123
    assert event.event_type == "login"
