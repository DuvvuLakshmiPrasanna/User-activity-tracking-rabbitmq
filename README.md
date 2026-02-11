# Event-Driven User Activity Tracking Service with RabbitMQ

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Project Structure](#project-structure)
4. [Prerequisites](#prerequisites)
5. [Setup Instructions](#setup-instructions)
6. [Running the Application](#running-the-application)
7. [API Documentation](#api-documentation)
8. [Database Schema](#database-schema)
9. [Running Tests](#running-tests)
10. [Health Checks](#health-checks)
11. [Error Handling and Resilience](#error-handling-and-resilience)
12. [Graceful Shutdown](#graceful-shutdown)
13. [Configuration](#configuration)
14. [Troubleshooting](#troubleshooting)
15. [Challenges and Solutions](#challenges-and-solutions)

## Overview

This project implements a **production-ready, event-driven user activity tracking system** using RabbitMQ as the message broker and MySQL for persistent storage. The system is designed to handle high-volume user activity events asynchronously, ensuring decoupled services and scalable architecture.

### Key Features

- **Event-Driven Architecture**: Producer publishes events to RabbitMQ; Consumer processes them independently
- **Asynchronous Processing**: Non-blocking API calls with background message consumption
- **Data Persistence**: All events stored in MySQL with rich metadata support
- **Comprehensive Error Handling**: Graceful error management and recovery
- **Health Checks**: Real-time service dependency verification
- **Scalable Design**: Easy to add multiple consumers for horizontal scaling
- **Production-Ready**: Includes logging, error handling, and graceful shutdown

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Producer API Service                          │
│                    (FastAPI + Python)                            │
│  POST /api/v1/events/track  ──────┐                              │
│  GET /health                      │                              │
└───────────────────────────────────┼──────────────────────────────┘
                                    │ Publishes UserActivityEvent
                                    ▼
                        ┌───────────────────────┐
                        │ RabbitMQ - Queue      │
                        │ user_activity_events  │
                        │ (Message Broker)      │
                        └───────────────────────┘
                                    │ Consumes messages
                                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Consumer Service                               │
│                   (FastAPI + Python)                             │
│  GET /health                                                     │
│  Background Worker Thread Processing Messages                    │
└────────────────────────┬──────────────────────────────────────────┘
                         │ Persists to
                         ▼
                    ┌──────────────┐
                    │ MySQL 8.0    │
                    │ Database     │
                    │ user_        │
                    │ activities   │
                    └──────────────┘
```

## Project Structure

```
.
├── producer-service/              # Producer API implementation
│   ├── Dockerfile                 # Docker image for producer
│   ├── requirements.txt            # Python dependencies
│   └── src/
│       └── main.py                # FastAPI application with /api/v1/events/track endpoint
├── consumer-service/              # Consumer worker implementation
│   ├── Dockerfile                 # Docker image for consumer
│   ├── requirements.txt            # Python dependencies
│   └── src/
│       ├── consumer_app.py         # FastAPI health API and lifecycle management
│       └── worker.py               # Event consumer and database logic
├── db/
│   └── init.sql                   # MySQL schema initialization
├── tests/                         # Comprehensive test suites
│   ├── producer/
│   │   ├── test_producer_api.py   # API validation tests
│   │   └── test_integration.py    # Integration tests
│   └── consumer/
│       ├── test_worker.py         # Worker logic tests
│       └── test_integration.py    # Integration tests
├── docker-compose.yml             # Orchestration for all services
├── .env.example                   # Environment template
└── README.md                      # This file
```

## Prerequisites

- **Docker Desktop** (version 20.10+) or Docker/Docker Compose installed
- **Git** for cloning the repository
- **Approximately 2GB** free disk space for images and volumes
- **Internet connection** to download base images and dependencies

## Setup Instructions

### 1. Clone or Download the Repository

```bash
cd your-workspace
# If cloning: git clone <repo-url>
# Or navigate to the project directory
cd user-activity-tracking-rabbitmq
```

### 2. Create Environment File

```bash
# Copy the example environment file
cp .env.example .env

# The .env file contains all default values needed
# Default values:
# - RABBITMQ_HOST: rabbitmq
# - RABBITMQ_PORT: 5672
# - RABBITMQ_HOST_PORT: 5673 (for host access)
# - MYSQL_HOST: mysql
# - MYSQL_PORT: 3306
# - MYSQL_HOST_PORT: 3308 (for host access)
# - PRODUCER_HOST_PORT: 8002
# - CONSUMER_HOST_PORT: 8003
```

### 3. Build and Start Services

```bash
# Start all services (builds images and starts containers)
docker-compose up --build

# First run may take 2-3 minutes to download base images and build
# You'll see logs from all services when services start
```

### 4. Verify Services are Running

```bash
# In another terminal, check service health
curl http://localhost:8002/health  # Producer health
curl http://localhost:8003/health  # Consumer health

# Both should return HTTP 200 with {"status": "ok"}
```

### 5. Optional: Access Web UIs

```bash
# RabbitMQ Management UI
# URL: http://localhost:15673
# Username: guest
# Password: guest

# MySQL is accessible at localhost:3308
# Username: root
# Password: root_password
```

## Running the Application

### Starting Services

```bash
# Start all services in foreground (see logs)
docker-compose up

# Or start in background
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Sending Test Events

```bash
# Test the API with a valid event
curl -X POST http://localhost:8002/api/v1/events/track \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 123,
    "event_type": "page_view",
    "timestamp": "2023-10-27T10:00:00Z",
    "metadata": {
      "page_url": "/products/item-xyz",
      "session_id": "abc123",
      "user_agent": "Mozilla/5.0"
    }
  }'

# Expected response (202 Accepted):
# {
#   "status": "accepted",
#   "queued_at": "2023-10-27T10:05:32.123456Z"
# }
```

### Querying Stored Events

```bash
# Access MySQL container
docker-compose exec mysql mysql -u root -proot_password -D user_activity_db

# Query events (inside MySQL)
SELECT * FROM user_activities;
SELECT COUNT(*) as total_events FROM user_activities;
SELECT event_type, COUNT(*) as count FROM user_activities GROUP BY event_type;
```

## API Documentation

### Producer API Endpoint

#### POST /api/v1/events/track

**Purpose**: Accept and publish user activity events to the message queue.

**Request Body Schema**:

```json
{
  "user_id": 123,
  "event_type": "page_view",
  "timestamp": "2023-10-27T10:00:00Z",
  "metadata": {
    "page_url": "/products/item-xyz",
    "session_id": "abc123"
  }
}
```

**Field Descriptions**:

| Field      | Type              | Required | Constraints      | Description                                          |
| ---------- | ----------------- | -------- | ---------------- | ---------------------------------------------------- |
| user_id    | integer           | Yes      | ≥ 1              | Unique user identifier                               |
| event_type | string            | Yes      | 1-50 chars       | Activity type (login, logout, page_view, etc.)       |
| timestamp  | string (ISO 8601) | Yes      | Valid ISO format | Event occurrence time (e.g., "2023-10-27T10:00:00Z") |
| metadata   | object            | Yes      | JSON/dict        | Flexible event metadata (page_url, session_id, etc.) |

**Response**:

- **HTTP 202 Accepted** (Success):

  ```json
  {
    "status": "accepted",
    "queued_at": "2023-10-27T10:05:32.123456Z"
  }
  ```

- **HTTP 400 Bad Request** (Validation Error):

  ```json
  {
    "detail": [
      {
        "loc": ["body", "user_id"],
        "msg": "ensure this value is greater than 0",
        "type": "value_error.number.not_gt",
        "ctx": { "limit_value": 0 }
      }
    ]
  }
  ```

- **HTTP 503 Service Unavailable** (RabbitMQ Unreachable):
  ```json
  {
    "detail": "Failed to publish event"
  }
  ```

**Example Requests**:

```bash
# Valid event - page view
curl -X POST http://localhost:8002/api/v1/events/track \
  -H "Content-Type: application/json" \
  -d '{"user_id": 1, "event_type": "page_view", "timestamp": "2023-10-27T10:00:00Z", "metadata": {}}'

# Valid event - login with metadata
curl -X POST http://localhost:8002/api/v1/events/track \
  -H "Content-Type: application/json" \
  -d '{"user_id": 42, "event_type": "login", "timestamp": "2023-10-27T10:15:00Z", "metadata": {"ip": "192.168.1.1", "device": "mobile"}}'

# Invalid - missing user_id
curl -X POST http://localhost:8002/api/v1/events/track \
  -H "Content-Type: application/json" \
  -d '{"event_type": "login", "timestamp": "2023-10-27T10:00:00Z", "metadata": {}}'
# Returns 400 Bad Request

# Invalid - negative user_id
curl -X POST http://localhost:8002/api/v1/events/track \
  -H "Content-Type: application/json" \
  -d '{"user_id": -5, "event_type": "login", "timestamp": "2023-10-27T10:00:00Z", "metadata": {}}'
# Returns 400 Bad Request
```

#### GET /health

**Purpose**: Check if Producer API is operational and connected to RabbitMQ.

**Response**:

- **HTTP 200 OK** (Healthy):

  ```json
  {
    "status": "ok"
  }
  ```

- **HTTP 503 Service Unavailable** (RabbitMQ Unreachable):
  Any error response indicates RabbitMQ is unavailable.

### Consumer Health Endpoint

#### GET /health

**Purpose**: Check if Consumer Service is operational and connected to both RabbitMQ and MySQL.

**Response**:

- **HTTP 200 OK** (Healthy): Services are operational
- **HTTP 503 Service Unavailable**: RabbitMQ or MySQL unavailable

## Database Schema

### MySQL Table: user_activities

Created automatically in [db/init.sql](db/init.sql):

```sql
CREATE TABLE IF NOT EXISTS user_activities (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    timestamp DATETIME NOT NULL,
    metadata JSON
);
```

**Column Specifications**:

| Column     | Type        | Key     | Attributes     | Purpose                                       |
| ---------- | ----------- | ------- | -------------- | --------------------------------------------- |
| id         | INT         | PRIMARY | AUTO_INCREMENT | Unique record identifier                      |
| user_id    | INT         | -       | NOT NULL       | Reference to user                             |
| event_type | VARCHAR(50) | -       | NOT NULL       | Category of activity (login, page_view, etc.) |
| timestamp  | DATETIME    | -       | NOT NULL       | When event occurred (UTC)                     |
| metadata   | JSON        | -       | Nullable       | Flexible event-specific data                  |

**Example Records**:

```sql
-- Record 1
INSERT INTO user_activities VALUES (1, 123, 'login', '2023-10-27 10:00:00', '{"ip":"192.168.1.1"}');

-- Record 2
INSERT INTO user_activities VALUES (2, 123, 'page_view', '2023-10-27 10:05:00', '{"url":"/dashboard","duration":45}');

-- Query
SELECT id, user_id, event_type, timestamp, metadata FROM user_activities WHERE user_id = 123;
```

## Running Tests

### Unit Tests (Producer Service)

Tests the API validation and request/response logic without RabbitMQ:

```bash
# Run all producer tests
docker-compose exec producer-service pytest tests/producer/ -v

# Run specific test
docker-compose exec producer-service pytest tests/producer/test_producer_api.py::test_track_event_success -v

# Run with coverage
docker-compose exec producer-service pytest tests/producer/ --cov=src --cov-report=term-missing
```

**Producer Tests Include**:

- ✓ Successful event tracking (202 response)
- ✓ Missing user_id validation (400 response)
- ✓ Invalid user_id type (400 response)
- ✓ Negative user_id validation (400 response)
- ✓ Missing/empty event_type validation
- ✓ Event_type length validation (max 50)
- ✓ Missing/invalid timestamp validation
- ✓ Missing metadata validation
- ✓ Invalid metadata type validation (must be JSON object)
- ✓ Timestamp format variations (Z suffix, timezone offset, no timezone)
- ✓ Complex nested metadata handling
- ✓ Health check endpoint
- ✓ Model validation

### Unit Tests (Consumer Service)

Tests the message parsing and database logic without RabbitMQ:

```bash
# Run all consumer tests
docker-compose exec consumer-service pytest tests/consumer/ -v

# Run specific test
docker-compose exec consumer-service pytest tests/consumer/test_worker.py::test_process_message_valid -v

# Run with coverage
docker-compose exec consumer-service pytest tests/consumer/ --cov=src --cov-report=term-missing
```

**Consumer Tests Include**:

- ✓ Valid message processing
- ✓ Invalid JSON handling
- ✓ Invalid UTF-8 handling
- ✓ Missing required fields detection
- ✓ Database insert errors handling
- ✓ Timestamp format parsing (Z, timezone offset, no timezone)
- ✓ Metadata validation (dict required)
- ✓ Large metadata handling
- ✓ Multiple event types
- ✓ Type conversions (user_id to int, etc.)
- ✓ RabbitMQ connection check
- ✓ MySQL connection check

### Complete Test Run

```bash
# Run all tests for both services
docker-compose up -d
docker-compose exec producer-service pytest tests/producer/ -v
docker-compose exec consumer-service pytest tests/consumer/ -v

# Verify no errors in logs
docker-compose logs producer-service | grep -i error
docker-compose logs consumer-service | grep -i error
```

### Test Coverage Summary

- **Total Test Cases**: 40+ tests
- **Producer Tests**: 20+ validation and API tests
- **Consumer Tests**: 20+ parsing and processing tests
- **Coverage**: Core requirements fully tested

## Health Checks

### Health Check Configuration

Both services include health checks defined in docker-compose.yml. Services are verified on startup before dependent services begin.

**RabbitMQ Health Check**:

```yaml
healthcheck:
  test: rabbitmq-diagnostics -q ping
  interval: 30s
  timeout: 30s
  retries: 3
```

**MySQL Health Check**:

```yaml
healthcheck:
  test: ["CMD", "mysqladmin", "ping", "-h", "localhost"]
  interval: 5s
  timeout: 5s
  retries: 5
```

### Checking Health Status

```bash
# Check individual service health
docker-compose ps

# Manual health verification
curl http://localhost:8002/health  # Producer
curl http://localhost:8003/health  # Consumer
```

## Error Handling and Resilience

### Producer Service Error Handling

**Request Validation (400 Bad Request)**:

- Missing required fields (user_id, event_type, timestamp, metadata)
- Invalid data types (user_id must be integer)
- Value constraints (user_id ≥ 1, event_type 1-50 chars)
- Invalid timestamp format

**RabbitMQ Unavailability (503 Service Unavailable)**:

- Service detects RabbitMQ connection failure
- Returns 503 instead of crashing
- Health check fails appropriately

### Consumer Service Error Handling

**Invalid Message Format**:

- JSON parse errors logged, message acknowledged to prevent queue blockage
- Malformed events don't crash the consumer
- Processing continues with next message

**Database Errors**:

- Connection failures trigger retry loop
- Transient errors don't lose messages (RabbitMQ retries)
- Consumer restarts connection after exponential backoff

**Message Acknowledgment**:

- Messages only acknowledged after successful processing
- Failed messages are redelivered by RabbitMQ
- No message loss even if consumer crashes

### Resilience Features

1. **Graceful Degradation**: Services fail with appropriate HTTP codes (400, 503)
2. **Retry Logic**: Consumer automatically retries failed connections
3. **Message Durability**: RabbitMQ queue configured with durable=True
4. **Connection Pooling**: Automatic connection management
5. **Timeout Protection**: All connections have timeouts to prevent hanging

## Graceful Shutdown

### Producer Service Shutdown

Services receive SIGTERM signals and shut down gracefully:

- Logs shutdown message
- Closes any open connections
- Exits cleanly

### Consumer Service Shutdown

- Receives SIGTERM signal
- Sets stop event flag
- Current message processing completes
- Consumer thread joins with 5-second timeout
- Acknowledges final message if needed
- All connections closed gracefully
- Exits cleanly

### Testing Graceful Shutdown

```bash
# Start services
docker-compose up -d

# Send shutdown signal
docker-compose down

# Observe logs for graceful shutdown messages
docker-compose logs consumer-service | grep "shutdown"
```

## Configuration

### Environment Variables

All configuration managed via environment variables in `.env`:

```dotenv
# RabbitMQ Configuration
RABBITMQ_HOST=rabbitmq              # Container hostname
RABBITMQ_PORT=5672                  # Container internal port
RABBITMQ_HOST_PORT=5673             # Host access port
RABBITMQ_MANAGEMENT_PORT=15673      # Management UI port
RABBITMQ_USER=guest                 # Username
RABBITMQ_PASSWORD=guest             # Password
RABBITMQ_QUEUE=user_activity_events # Queue name

# Service Ports (host)
PRODUCER_HOST_PORT=8002             # Producer API access port
CONSUMER_HOST_PORT=8003             # Consumer API access port

# MySQL Configuration
MYSQL_HOST=mysql                    # Container hostname
MYSQL_PORT=3306                     # Container internal port
MYSQL_HOST_PORT=3308                # Host access port
MYSQL_USER=root                     # Database user
MYSQL_PASSWORD=root_password        # Database password
MYSQL_DB=user_activity_db           # Database name
```

### Customizing Configuration

To change ports or credentials:

```bash
# Edit .env file
nano .env

# Example: Change producer port to 9000
PRODUCER_HOST_PORT=9000

# Rebuild and restart
docker-compose down
docker-compose up --build
```

## Troubleshooting

### Services Won't Start

**Problem**: Services exit immediately or fail to start

**Solutions**:

```bash
# Check logs for errors
docker-compose logs

# Check specific service
docker-compose logs producer-service
docker-compose logs consumer-service

# Verify port availability
lsof -i :8002  # Producer port
lsof -i :8003  # Consumer port

# Or change ports in .env and rebuild
docker-compose down
docker-compose up --build
```

### RabbitMQ Connection Refused

**Problem**: Services can't connect to RabbitMQ

**Solutions**:

```bash
# Verify RabbitMQ is running
docker-compose ps

# Check RabbitMQ logs
docker-compose logs rabbitmq

# Restart RabbitMQ
docker-compose restart rabbitmq
```

### MySQL Connection Issues

**Problem**: Consumer can't connect to MySQL

**Solutions**:

```bash
# Verify MySQL is running
docker-compose ps

# Check MySQL logs
docker-compose logs mysql

# Restart MySQL
docker-compose restart mysql
```

### Events Not Reaching Database

**Problem**: API accepts events but they don't appear in database

**Debugging Steps**:

```bash
# Check consumer logs
docker-compose logs consumer-service -f

# Verify database table
docker-compose exec mysql mysql -u root -proot_password -D user_activity_db -e "SELECT COUNT(*) FROM user_activities;"

# Check for errors
docker-compose logs consumer-service | grep -i error
```

### Tests Failing

**Problem**: Tests fail locally or in container

**Solutions**:

```bash
# Run tests with verbose output
docker-compose exec producer-service pytest tests/producer/ -vv

# Check test logs
docker-compose exec consumer-service pytest tests/consumer/ -vv
```

## Challenges and Solutions

### Challenge 1: Event-Driven vs Traditional Architecture

**Problem**: Many developers are familiar with synchronous request-response patterns, making async/event-driven unfamiliar.

**Solution Implemented**:

- Producer returns HTTP 202 immediately (not waiting for processing)
- Consumer runs in background thread
- Clear separation of concerns between services
- Comprehensive logging at each step

### Challenge 2: Message Loss Prevention

**Problem**: In async systems, messages can be lost if consumer crashes or database fails.

**Solution Implemented**:

- RabbitMQ queue configured with durable=True for persistence
- Consumer uses message acknowledgment only after successful DB insertion
- Failed messages automatically redelivered by RabbitMQ
- Health checks ensure dependencies before processing

### Challenge 3: Handling Malformed Messages

**Problem**: Consumer might crash if receiving invalid event format.

**Solution Implemented**:

- Try-except blocks catch all parsing errors
- Failed messages logged with full context
- Messages acknowledged even on failure to prevent queue blockage
- Optional dead-letter queue support for complete traceability

### Challenge 4: Database Connection Management

**Problem**: Long-lived database connections can timeout or become stale.

**Solution Implemented**:

- Fresh connection for each event
- Connection timeouts configured to 5 seconds
- Automatic retry loop with exponential backoff
- Health checks verify connectivity

### Challenge 5: Service Dependencies

**Problem**: Consumer needs both RabbitMQ and MySQL ready; incomplete startup causes issues.

**Solution Implemented**:

- Docker Compose health checks ensure proper startup order
- depends_on with condition: service_healthy enforces ordering
- Consumer gracefully handles connection failures
- Health endpoints verify all dependencies

### Challenge 6: Testing Async Systems

**Problem**: Testing asynchronous systems requires careful coordination and understanding.

**Solution Implemented**:

- Unit tests mock external dependencies (RabbitMQ, MySQL)
- Integration tests use real Docker services when needed
- Tests verify both success and failure paths
- 40+ test cases covering all core requirements

## Useful Commands

```bash
# View all services status
docker-compose ps

# View real-time logs
docker-compose logs -f

# View logs for specific service
docker-compose logs -f producer-service

# Execute command in running container
docker-compose exec producer-service bash

# Remove all containers and volumes
docker-compose down -v

# Stop services without removing
docker-compose stop

# Start stopped services
docker-compose start

# View resource usage
docker stats
```

## Database Queries

```bash
# Connect to MySQL
docker-compose exec mysql mysql -u root -proot_password -D user_activity_db

# Count total events
SELECT COUNT(*) as total_events FROM user_activities;

# Events by type
SELECT event_type, COUNT(*) as count FROM user_activities GROUP BY event_type;

# Events by user
SELECT user_id, COUNT(*) as count FROM user_activities GROUP BY user_id;

# Recent events
SELECT * FROM user_activities ORDER BY timestamp DESC LIMIT 10;
```

---

**Project Status**: ✅ Production Ready  
**Last Updated**: February 2026  
**Difficulty Level**: Intermediate  
**Estimated Learning Time**: 30-40 hours

For issues or questions, check the Troubleshooting section or review service logs with `docker-compose logs`.
