# Streaming Annotations API - Architecture & Design Documentation

## Table of Contents
1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Design Philosophy](#design-philosophy)
4. [API Reference](#api-reference)
5. [Implementation Details](#implementation-details)
6. [Best Practices](#best-practices)
7. [Deployment Guide](#deployment-guide)
8. [Testing](#testing)
9. [Performance Considerations](#performance-considerations)

## Overview

The Streaming Annotations API is a FastAPI-based implementation that follows OpenAI's Responses API patterns while providing specialized functionality for handling streaming annotations. The system is designed to handle asynchronous file generation and annotation processing, enabling real-time updates to content with placeholder links.

### Key Features

- **Streaming Response Generation**: Real-time streaming of response content using Server-Sent Events (SSE)
- **Placeholder Link Management**: Automatic detection and tracking of `sandbox://` placeholder links
- **Dynamic Link Rewriting**: Asynchronous replacement of placeholder links with actual download URLs
- **Background Processing**: Support for long-running tasks with status polling
- **Container-Based File Management**: Organized file storage using container and file ID patterns
- **OpenAI API Compatibility**: Follows OpenAI Responses API structure and conventions

## Architecture

### System Components

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Client Apps   │───▶│   FastAPI App    │───▶│ AnnotationSvc   │
│                 │    │                  │    │                 │
│ - Web Frontend  │    │ - REST Endpoints │    │ - Core Logic    │
│ - Mobile Apps   │    │ - SSE Streaming  │    │ - Link Tracking │
│ - CLI Tools     │    │ - CORS Support   │    │ - File Mgmt     │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌──────────────────┐
                       │  Data Storage    │
                       │                  │
                       │ - In-Memory      │
                       │ - Response Cache │
                       │ - Task Queue     │
                       └──────────────────┘
```

### Component Details

#### 1. FastAPI Application (`app/main.py`)
- **Role**: Web server and API gateway
- **Responsibilities**: 
  - HTTP request/response handling
  - Authentication and CORS
  - Request validation and serialization
  - Error handling and logging
  - Server-Sent Events streaming

#### 2. Annotation Service (`app/services.py`)
- **Role**: Core business logic engine
- **Responsibilities**:
  - Response creation and management
  - Placeholder link detection using regex
  - Asynchronous annotation processing
  - Dynamic content rewriting
  - Background task coordination

#### 3. Data Models (`app/models.py`)
- **Role**: Data structure definitions
- **Responsibilities**:
  - Pydantic model definitions
  - Data validation and serialization
  - Type safety and documentation
  - API contract definition

### Data Flow

1. **Request Initiation**: Client sends request to create response
2. **Response Creation**: Service generates response with placeholder links
3. **Link Detection**: Regex-based detection of `sandbox://` links
4. **Content Streaming**: Real-time streaming of generated content
5. **Annotation Processing**: Asynchronous handling of file annotations
6. **Link Rewriting**: Dynamic replacement of placeholders with URLs
7. **Client Update**: Streaming updates sent to client

## Design Philosophy

### 1. OpenAI API Compatibility

The API is designed to be compatible with OpenAI's Responses API structure:

```python
# OpenAI-style request
{
    "model": "gpt-4o",
    "input": "Generate analysis report",
    "stream": true,
    "background": false
}

# OpenAI-style response
{
    "id": "resp_abc123",
    "created_at": "2025-01-11T19:20:00Z",
    "status": "completed",
    "model": "gpt-4o",
    "output": [...],
    "usage": {...}
}
```

### 2. Asynchronous Processing

The system embraces asynchronous patterns throughout:

- **Async/await**: All I/O operations use async patterns
- **Background tasks**: Long-running operations don't block requests
- **Event-driven**: Annotations arrive independently from text generation
- **Non-blocking streams**: Clients can consume streams without blocking

### 3. Progressive Enhancement

Content is delivered progressively:

1. **Initial render**: Placeholder links displayed immediately
2. **Stream updates**: Text content arrives in real-time
3. **Annotation updates**: File links updated as annotations arrive
4. **Final state**: Complete response with all links resolved

### 4. Separation of Concerns

Clear separation between different responsibilities:

- **API Layer**: HTTP handling, validation, serialization
- **Service Layer**: Business logic, state management
- **Data Layer**: Models, validation, type safety
- **Testing Layer**: Comprehensive test coverage

## API Reference

### Core Endpoints

#### POST /responses
Create a new response with optional streaming and background processing.

**Request Body:**
```json
{
    "model": "gpt-4o",
    "input": "Generate a report with data files",
    "stream": false,
    "background": false,
    "max_output_tokens": 4096,
    "temperature": 1.0,
    "metadata": {}
}
```

**Response:**
```json
{
    "id": "resp_abc123",
    "created_at": "2025-01-11T19:20:00Z",
    "status": "completed",
    "model": "gpt-4o",
    "input": [...],
    "output": [...],
    "usage": {...},
    "placeholder_links": [...],
    "annotations": [...]
}
```

#### GET /responses/{response_id}
Retrieve a specific response by ID.

**Response:** Same as POST /responses

#### GET /responses/{response_id}/stream
Stream response content using Server-Sent Events.

**Response Headers:**
```
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive
```

**Event Types:**
- `response.start`: Stream initiation
- `response.output_text.delta`: Text chunk
- `response.output_text.done`: Text completion
- `response.annotation`: Annotation data
- `response.done`: Stream completion
- `error`: Error information

#### POST /responses/{response_id}/annotations
Add annotation to existing response.

**Request Body:**
```json
{
    "response_id": "resp_abc123",
    "container_id": "container_456",
    "file_id": "file_789",
    "filename": "analysis.csv",
    "file_size": 1024,
    "mime_type": "text/csv"
}
```

#### GET /containers/{container_id}/files/{file_id}/content
Generate download URL for file content.

**Response:**
```json
{
    "download_url": "https://api.example.com/containers/456/files/789/content",
    "container_id": "container_456",
    "file_id": "file_789",
    "filename": "analysis.csv"
}
```

### Management Endpoints

#### GET /responses
List responses with optional filtering.

**Query Parameters:**
- `limit`: Maximum responses to return (default: 20)
- `status`: Filter by status (queued, in_progress, completed, failed, cancelled)

#### POST /responses/{response_id}/cancel
Cancel a background response.

#### DELETE /responses/{response_id}
Delete a response.

#### GET /health
Health check endpoint.

## Implementation Details

### Placeholder Link Detection

The system uses regex to detect placeholder links in generated content:

```python
placeholder_regex = re.compile(r"\[([^\]]+)\]\(sandbox:/mnt/data/([^)]+)\)")
```

**Pattern Breakdown:**
- `\[([^\]]+)\]`: Captures markdown link text
- `\(sandbox:/mnt/data/([^)]+)\)`: Captures sandbox URL with filename

**Example Matches:**
- `[Report](sandbox:/mnt/data/report.pdf)` → filename: `report.pdf`
- `[Data](sandbox:/mnt/data/analysis.csv)` → filename: `analysis.csv`

### Dynamic Link Rewriting

When annotations arrive, the system performs content rewriting:

```python
def rewrite_content_with_annotations(self, content: str, annotations: List[Annotation]) -> str:
    rewritten_content = content
    filename_to_annotation = {ann.filename: ann for ann in annotations if ann.download_url}
    
    for match in self.placeholder_regex.finditer(content):
        placeholder = match.group(0)
        filename = match.group(2)
        display_text = match.group(1)
        
        if filename in filename_to_annotation:
            annotation = filename_to_annotation[filename]
            new_link = f"[{display_text}]({annotation.download_url})"
            rewritten_content = rewritten_content.replace(placeholder, new_link)
    
    return rewritten_content
```

### Server-Sent Events Implementation

Streaming uses FastAPI's `StreamingResponse`:

```python
async def generate_events():
    async for event in service.stream_response(response_id):
        event_data = {
            "type": event.type.value,
            "sequence_number": event.sequence_number,
            "response_id": event.response_id,
            "delta": event.delta,  # Text chunk
            "annotation": event.annotation  # Annotation data
        }
        yield f"data: {json.dumps(event_data)}\\n\\n"

return StreamingResponse(
    generate_events(),
    media_type="text/event-stream",
    headers={"Cache-Control": "no-cache"}
)
```

### Background Task Management

Background processing uses asyncio tasks:

```python
async def create_response(self, ..., background: bool = False):
    response = Response(...)
    self.responses[response.id] = response
    
    if background:
        task = asyncio.create_task(self._process_response_background(response.id))
        self.background_tasks[response.id] = task
    else:
        await self._process_response(response.id)
    
    return response
```

### State Management

Responses are stored in memory with status tracking:

```python
class ResponseStatus(str, Enum):
    QUEUED = "queued"          # Waiting to process
    IN_PROGRESS = "in_progress" # Currently processing
    COMPLETED = "completed"     # Successfully finished
    FAILED = "failed"          # Error occurred
    CANCELLED = "cancelled"     # User cancelled
```

## Best Practices

### 1. Client Implementation

**Stream Handling:**
```javascript
const eventSource = new EventSource('/responses/resp_123/stream');

eventSource.onmessage = function(event) {
    const data = JSON.parse(event.data);
    
    switch(data.type) {
        case 'response.output_text.delta':
            appendTextChunk(data.delta);
            break;
        case 'response.annotation':
            updateDownloadLink(data.annotation);
            break;
        case 'response.done':
            finalizeResponse();
            break;
    }
};
```

**Placeholder Link Handling:**
```javascript
// Render placeholder initially
function renderPlaceholder(filename) {
    return `<a href="#" class="pending-file" data-filename="${filename}">
        ${filename} (preparing...)
    </a>`;
}

// Update with real URL when annotation arrives
function updateDownloadLink(annotation) {
    const elements = document.querySelectorAll(`[data-filename="${annotation.filename}"]`);
    elements.forEach(el => {
        el.href = annotation.download_url;
        el.textContent = annotation.filename;
        el.classList.remove('pending-file');
    });
}
```

### 2. Error Handling

**Graceful Degradation:**
```python
try:
    annotation = await service.add_annotation(...)
except ValueError as e:
    # Response not found
    raise HTTPException(status_code=404, detail=str(e))
except Exception as e:
    # Unexpected error
    logger.error(f"Annotation error: {e}")
    raise HTTPException(status_code=500, detail="Annotation processing failed")
```

**Stream Error Recovery:**
```javascript
eventSource.onerror = function(event) {
    console.error('Stream error:', event);
    // Implement reconnection logic
    setTimeout(() => {
        reconnectStream();
    }, 5000);
};
```

### 3. Performance Optimization

**Memory Management:**
```python
# Limit response cache size
MAX_RESPONSES = 1000

def cleanup_old_responses(self):
    if len(self.responses) > MAX_RESPONSES:
        # Remove oldest responses
        sorted_responses = sorted(
            self.responses.items(),
            key=lambda x: x[1].created_at
        )
        for response_id, _ in sorted_responses[:-MAX_RESPONSES]:
            del self.responses[response_id]
```

**Streaming Efficiency:**
```python
# Use appropriate chunk sizes
chunk_size = 10  # Balance between responsiveness and efficiency

for i in range(0, len(text_content), chunk_size):
    chunk = text_content[i:i+chunk_size]
    yield StreamingEvent(
        type=EventType.RESPONSE_OUTPUT_TEXT_DELTA,
        delta=chunk
    )
    await asyncio.sleep(0.05)  # Prevent overwhelming client
```

## Deployment Guide

### Development Setup

1. **Install Dependencies:**
```bash
cd /path/to/annotations-api
pip install -r requirements.txt
```

2. **Start Development Server:**
```bash
# Using server script
python server.py

# Or directly with uvicorn
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

3. **Access API:**
- **Enhanced Swagger Documentation:** http://localhost:8000/docs
  - Interactive API testing with detailed examples
  - Complete parameter validation and descriptions  
  - Real-world request/response examples
  - Organized endpoint groupings by functionality
- **Alternative ReDoc Interface:** http://localhost:8000/redoc
- **OpenAPI Schema:** http://localhost:8000/openapi.json
- **Health Check:** http://localhost:8000/health
- **Root Endpoint:** http://localhost:8000/

### API Documentation & Testing

The FastAPI application now includes **comprehensive interactive documentation** via Swagger UI. The enhanced documentation provides:

**Key Features:**
- **Complete endpoint documentation** with detailed descriptions and examples
- **Interactive testing interface** - test all endpoints directly from the browser
- **Detailed request/response schemas** with validation rules and examples
- **Parameter validation** with constraints and format specifications
- **Organized endpoint groupings**: Root, Responses, Streaming, Annotations, Response Management, File Management, System

**Documentation Access:**
- **Primary Interface:** `http://localhost:8000/docs` - Enhanced Swagger UI with examples
- **Alternative Interface:** `http://localhost:8000/redoc` - Clean ReDoc presentation  
- **API Schema:** `http://localhost:8000/openapi.json` - Raw OpenAPI specification

**Example Request Bodies:** Each endpoint includes realistic examples showing:
- OpenAI-compatible request formats
- Placeholder link patterns: `[Report](sandbox:/mnt/data/sales_report.csv)`
- Proper response streaming configurations
- File annotation structures

### Quick Testing Guide

**1. Test Response Creation (via Swagger UI):**
```json
{
  "model": "gpt-4o",
  "input": "Generate a sales analysis with: [Report](sandbox:/mnt/data/sales_report.csv) and [Chart](sandbox:/mnt/data/chart.png)",
  "stream": true,
  "temperature": 0.7
}
```

**2. Test Streaming Response:**
- Use the `/responses/{response_id}/stream` endpoint
- Copy a response ID from a created response
- Watch real-time Server-Sent Events in the browser

**3. Test Annotation Addition:**
```json
{
  "response_id": "resp_123abc456def",
  "container_id": "container_789",
  "file_id": "file_456", 
  "filename": "sales_report.csv",
  "file_size": 15648,
  "mime_type": "text/csv"
}
```

**4. Test File Download URL Generation:**
- Use `/files/download-url` endpoint
- Provide container_id and file_id
- Get a generated download URL

### Quick Demo

**Launch Enhanced Documentation Demo:**
```bash
python swagger_demo.py
```

This script will:
- Start the FastAPI server with enhanced documentation
- Open the Swagger UI in your default browser
- Display all available testing scenarios
- Provide guided examples for each endpoint

The demo includes interactive examples for:
- Creating responses with placeholder links
- Real-time streaming with Server-Sent Events  
- Adding file annotations dynamically
- Generating secure download URLs
- Monitoring response lifecycle states

### Production Deployment

**Docker Configuration:**
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app/ ./app/
COPY server.py .

EXPOSE 8000

CMD ["python", "server.py"]
```

**Environment Variables:**
```bash
# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_LOG_LEVEL=info

# File Storage
BASE_DOWNLOAD_URL=https://files.example.com
STORAGE_BACKEND=s3

# Performance
MAX_RESPONSES=1000
CLEANUP_INTERVAL=3600
```

### Load Balancing

**nginx Configuration:**
```nginx
upstream annotation_api {
    server 127.0.0.1:8000;
    server 127.0.0.1:8001;
}

server {
    listen 80;
    location / {
        proxy_pass http://annotation_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        
        # SSE-specific headers
        proxy_set_header Cache-Control no-cache;
        proxy_set_header Connection '';
        proxy_http_version 1.1;
        chunked_transfer_encoding off;
        proxy_buffering off;
    }
}
```

## Testing

### Running Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=app --cov-report=html

# Run specific test categories
pytest tests/test_api.py::TestStreamingAnnotationsAPI -v
pytest tests/test_api.py::TestAnnotationService -v
```

### Test Categories

1. **Unit Tests**: Individual component testing
2. **Integration Tests**: End-to-end workflow testing
3. **Performance Tests**: Load and stress testing
4. **Error Handling Tests**: Edge case and error scenarios

### Example Test Scenarios

**Streaming Test:**
```python
@pytest.mark.asyncio
async def test_stream_response(self, async_client):
    # Create response
    create_response = await async_client.post("/responses", json={
        "model": "gpt-4o",
        "input": "Generate report",
        "stream": True
    })
    
    response_id = create_response.json()["id"]
    
    # Stream and verify events
    async with async_client.stream("GET", f"/responses/{response_id}/stream") as response:
        events = []
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
        
        assert events[0]["type"] == "response.start"
        assert events[-1]["type"] == "response.done"
```

**Annotation Test:**
```python
def test_complete_annotation_workflow(self, client):
    # Create response with placeholder
    response = client.post("/responses", json={
        "model": "gpt-4o",
        "input": "Generate analysis"
    })
    
    # Add annotation
    annotation = client.post(f"/responses/{response_id}/annotations", json={
        "response_id": response_id,
        "container_id": "test_container",
        "file_id": "test_file",
        "filename": "analysis.csv"
    })
    
    # Verify rewriting
    updated = client.get(f"/responses/{response_id}")
    assert "sandbox:/mnt/data/" not in updated.json()["output"][0]["content"][0]["text"]
```

## Performance Considerations

### Scalability Factors

1. **Memory Usage**: In-memory storage limits concurrent responses
2. **CPU Usage**: Regex processing and async task management
3. **Network**: SSE connections and streaming bandwidth
4. **I/O**: File operations and external API calls

### Optimization Strategies

**Response Caching:**
```python
from functools import lru_cache
import asyncio

class AnnotationService:
    def __init__(self):
        self.response_cache = {}
        self.cache_ttl = 3600  # 1 hour
    
    @lru_cache(maxsize=100)
    def get_cached_download_url(self, container_id: str, file_id: str) -> str:
        return self.generate_download_url(container_id, file_id, "cached")
```

**Connection Pooling:**
```python
import httpx

class AnnotationService:
    def __init__(self):
        self.http_client = httpx.AsyncClient(
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
            timeout=httpx.Timeout(30.0)
        )
```

**Background Cleanup:**
```python
async def periodic_cleanup(self):
    while True:
        await asyncio.sleep(3600)  # Every hour
        self.cleanup_old_responses()
        self.cleanup_completed_tasks()
```

### Monitoring Metrics

- **Response Times**: P50, P95, P99 latencies
- **Error Rates**: 4xx, 5xx error percentages
- **Memory Usage**: Response cache size and growth
- **Active Connections**: SSE connection count
- **Background Tasks**: Queue depth and processing time

---

## Conclusion

This Streaming Annotations API provides a comprehensive solution for handling asynchronous file annotations in streaming contexts. The architecture balances performance, scalability, and developer experience while maintaining compatibility with OpenAI's API patterns.

The system's key strengths include:
- **Real-time streaming** with Server-Sent Events
- **Flexible annotation processing** supporting various file types
- **Dynamic content rewriting** for seamless user experience
- **Comprehensive testing** ensuring reliability
- **Production-ready deployment** options

For questions, issues, or contributions, please refer to the project documentation or contact the development team.
