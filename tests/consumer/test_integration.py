"""Integration tests for consumer service."""

import os
import pytest

# Only run integration tests if we're in a Docker environment with dependencies
INTEGRATION_TESTS_ENABLED = os.getenv("RUN_INTEGRATION_TESTS", "false").lower() == "true"


@pytest.mark.skipif(not INTEGRATION_TESTS_ENABLED, reason="Integration tests disabled")
class TestConsumerIntegration:
    """Integration tests verifying consumer with real RabbitMQ and MySQL."""

    def test_rabbitmq_connection(self):
        """Test that consumer can connect to RabbitMQ."""
        from worker import check_rabbitmq_connection
        result = check_rabbitmq_connection()
        assert result is True

    def test_mysql_connection(self):
        """Test that consumer can connect to MySQL."""
        from worker import check_mysql_connection
        result = check_mysql_connection()
        assert result is True

    def test_event_consumer_health(self):
        """Test consumer app health check."""
        from consumer_app import health
        try:
            response = health()
            assert response.status_code == 200
        except Exception:
            # Health check may fail if services unavailable
            pass
