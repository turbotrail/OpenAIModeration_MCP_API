# OpenAI Moderation Service & MCP Tool

This project provides a comprehensive content moderation solution using OpenAI's Omni moderation model. It exposes a **FastAPI** service for HTTP-based interactions and a **Model Context Protocol (MCP)** server for LLM tool integration.

## Key Features

-   **Moderation API**: `POST /moderate` endpoint integrating OpenAI's `omni-moderation-latest` model.
-   **Authentication**: OAuth2 Password Bearer flow with JWT (JSON Web Tokens).
-   **Performance Caching**: Redis-based caching to serve repeated requests instantly (<10ms).
-   **MCP Integration**: `mcp_server.py` allows AI agents to use the moderation tool directly.
-   **Secure Connection**: Configured for Redis over SSL/TLS.

## Architecture

The project is consolidated into a single service (`mod_service.py`) that handles both authentication and moderation logic, simplifying deployment.

### Service Endpoints
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/token` | Exchange username/password for a JWT Access Token. | No |
| `POST` | `/moderate` | Submit text for moderation. Returns OpenAI analysis. | **Yes** (Bearer Token) |

## Prerequisites

-   Python 3.12+
-   Redis instance (with SSL enabled)
-   OpenAI API Key

## Configuration

The application authenticates with external services using a `.env` file. Ensure the following variables are set:

```env
OPENAI_API_KEY=sk-...
SECRET_KEY=your-secret-key...           # For JWT signing
REDIS_PASSWORD=your-redis-password
CA_CERT_PATH=/path/to/ca.pem            # Path to Redis CA Certificate
```

## Installation

1.  **Install Dependencies**:
    ```bash
    uv sync
    # Or manually:
    # pip install fastapi uvicorn openai python-dotenv redis fastapi-cache2 python-jose[cryptography] bcrypt python-multipart
    ```

2.  **Verify Redis Certificate**:
    Ensure your `ca.pem` file is in the project root or specified path.

## How Caching Implementation Works

We implemented a robust caching strategy to optimize costs and latency.

### The Challenge
We faced two main challenges with the standard `fastapi-cache2` library:
1.  **SSL/TLS Issues**: Connecting to Redis with self-signed certificates caused hostname verification errors.
2.  **POST Request Caching**: The standard `@cache` decorator often skips caching for `POST` requests or fails to generate unique keys based on the request body content reliably.

### The Solution

#### 1. Redis SSL Configuration
We configured the `redis` client to skip hostname verification (`ssl_cert_reqs="none"`) while still using SSL, allowing connections to our specific Redis instance.

#### 2. Manual Caching Logic
Instead of relying on the `@cache` decorator, we implemented **explicit manual caching** within the `/moderate` endpoint:

1.  **Key Generation**: We create a deterministic hash of the input text:
    ```python
    text_hash = hashlib.md5(body.text.encode()).hexdigest()
    cache_key = f"fastapi-cache:moderate:{text_hash}"
    ```
2.  **Lookup**: We check Redis for this key. If found, we return the cached JSON immediately (hitting **~8ms** response times).
3.  **Compute & Store**: If not found, we call OpenAI, Serialize the result to JSON, and store it in Redis with a 5-minute TTL (`expire=300`).

This approach ensures 100% cache reliability for identical text inputs, regardless of HTTP headers or other variable request factors.

## Running the Service

Start the FastAPI server:
```bash
uv run uvicorn mod_service:app --port 8000
```

## Usage Examples

### 1. Get Access Token
```bash
curl -X POST http://127.0.0.1:8000/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=secret"

# Response: {"access_token": "eyJhbG...", "token_type": "bearer"}
```

### 2. Moderate Content (Cached)
```bash
curl -X POST http://127.0.0.1:8000/moderate \
  -H "Authorization: Bearer <YOUR_ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"text": "I hate you"}'
```

## MCP Tool

Run the MCP server to expose moderation capabilities to an LLM:
```bash
uv run mcp_server.py
```
