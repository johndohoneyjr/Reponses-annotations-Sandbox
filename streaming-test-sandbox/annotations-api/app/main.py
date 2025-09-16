"""
FastAPI Application - Streaming Annotations API

This module implements the FastAPI web application with endpoints that mirror
the OpenAI Responses API structure, providing:

- Response creation and management
- Server-sent events streaming
- Asynchronous annotation processing
- File download URL generation
- Background task management

Architecture follows OpenAI's Responses API patterns with extensions for
annotation-specific functionality.
"""

import asyncio
import json
import logging
from typing import List, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Query, Path
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

from app.models import (
    Response, CreateResponseRequest, AnnotationRequest, FileDownloadRequest,
    ResponseStatus, StreamingEvent
)
from app.services import AnnotationService

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global service instance
annotation_service: Optional[AnnotationService] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    global annotation_service
    
    # Startup
    logger.info("Starting Streaming Annotations API")
    annotation_service = AnnotationService()
    
    yield
    
    # Shutdown
    logger.info("Shutting down Streaming Annotations API")
    if annotation_service:
        # Cancel any remaining background tasks
        for response_id, task in annotation_service.background_tasks.items():
            if not task.done():
                task.cancel()
                logger.info(f"Cancelled background task for response {response_id}")


# Create FastAPI application
app = FastAPI(
    title="Streaming Annotations API",
    description="""
    **FastAPI implementation for streaming annotations following OpenAI Responses API patterns**
    
    This API provides real-time streaming of AI responses with support for:
    - **Streaming text generation** with Server-Sent Events (SSE)
    - **Placeholder link detection** for `sandbox://` URLs
    - **Dynamic annotation processing** with file downloads
    - **Background task management** for long-running operations
    - **OpenAI-compatible API structure** for easy integration
    
    ## Key Features
    
    - 🌊 **Real-time Streaming**: Stream AI responses as they're generated
    - 📎 **Smart Annotations**: Automatically detect and process file references
    - 🔄 **Dynamic Updates**: Replace placeholder links with real download URLs
    - ⚡ **Async Processing**: Handle long-running tasks in the background
    - 🔗 **OpenAI Compatible**: Drop-in replacement for OpenAI Responses API
    
    ## Quick Start
    
    1. **Create a response**: `POST /responses`
    2. **Stream the content**: `GET /responses/{id}/stream` 
    3. **Add annotations**: `POST /responses/{id}/annotations`
    4. **Download files**: `GET /containers/{container_id}/files/{file_id}/content`
    
    ## Example Workflow
    
    ```python
    # 1. Create streaming response
    response = requests.post('/responses', json={
        "model": "gpt-4o",
        "input": "Generate report: [Data](sandbox:/mnt/data/analysis.csv)",
        "stream": True
    })
    
    # 2. Stream real-time updates
    for event in stream_events(response['id']):
        if event['type'] == 'response.output_text.delta':
            display_text_chunk(event['delta'])
    
    # 3. Add file annotation when ready
    requests.post(f"/responses/{response['id']}/annotations", json={
        "container_id": "container_123",
        "file_id": "file_456", 
        "filename": "analysis.csv"
    })
    ```
    """,
    version="1.0.0",
    contact={
        "name": "Streaming Annotations API",
        "email": "support@example.com",
        "url": "https://github.com/johndohoneyjr/streaming-annotations-api"
    },
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT"
    },
    servers=[
        {
            "url": "http://localhost:8000",
            "description": "Development server"
        },
        {
            "url": "https://api.example.com",
            "description": "Production server"
        }
    ],
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_annotation_service() -> AnnotationService:
    """Dependency to get annotation service instance"""
    if annotation_service is None:
        raise HTTPException(status_code=500, detail="Service not initialized")
    return annotation_service


@app.get(
    "/",
    tags=["Root"],
    summary="API Information",
    description="Get basic information about the Streaming Annotations API including available endpoints"
)
async def root():
    """
    **Root endpoint with API information**
    
    Returns basic information about the API including:
    - API name and version
    - Description of functionality  
    - Available endpoints
    - Links to documentation
    """
    return {
        "name": "Streaming Annotations API",
        "version": "1.0.0",
        "description": "FastAPI implementation following OpenAI Responses API patterns",
        "documentation": {
            "swagger_ui": "/docs",
            "redoc": "/redoc",
            "openapi_spec": "/openapi.json"
        },
        "endpoints": {
            "create_response": "POST /responses",
            "get_response": "GET /responses/{response_id}",
            "list_responses": "GET /responses",
            "stream_response": "GET /responses/{response_id}/stream",
            "add_annotation": "POST /responses/{response_id}/annotations",
            "cancel_response": "POST /responses/{response_id}/cancel",
            "delete_response": "DELETE /responses/{response_id}",
            "get_download_url": "GET /containers/{container_id}/files/{file_id}/content"
        },
        "features": [
            "Real-time streaming with Server-Sent Events",
            "Placeholder link detection and tracking", 
            "Dynamic annotation processing",
            "Background task management",
            "OpenAI Responses API compatibility"
        ]
    }


@app.post(
    "/responses", 
    response_model=Response,
    tags=["Responses"],
    summary="Create Response",
    description="Create a new response with optional streaming and background processing",
    responses={
        200: {
            "description": "Response created successfully",
            "content": {
                "application/json": {
                    "example": {
                        "id": "resp_abc123def456",
                        "created_at": "2025-09-10T19:20:00Z",
                        "status": "completed",
                        "model": "gpt-4o",
                        "input": [
                            {
                                "id": "msg_123",
                                "role": "user",
                                "content": [{"type": "text", "text": "Generate analysis report"}]
                            }
                        ],
                        "output": [
                            {
                                "id": "msg_456", 
                                "role": "assistant",
                                "content": [{"type": "text", "text": "I'll create an analysis report: [Report](sandbox:/mnt/data/analysis.csv)"}]
                            }
                        ],
                        "usage": {"input_tokens": 10, "output_tokens": 25, "total_tokens": 35},
                        "placeholder_links": [
                            {"placeholder": "[Report](sandbox:/mnt/data/analysis.csv)", "filename": "analysis.csv", "position": 35}
                        ],
                        "annotations": []
                    }
                }
            }
        },
        500: {"description": "Internal server error"}
    }
)
async def create_response(
    request: CreateResponseRequest,
    service: AnnotationService = Depends(get_annotation_service)
) -> Response:
    """
    Create a new response
    
    This endpoint follows the OpenAI Responses API format for creating responses.
    It supports both streaming and background processing modes.
    
    Args:
        request: Response creation request
        service: Annotation service dependency
        
    Returns:
        Created response object
    """
    try:
        # Convert input to string if it's a list of messages
        if isinstance(request.input, list):
            # For simplicity, concatenate all text content
            input_text = ""
            for msg in request.input:
                for content in msg.content:
                    if hasattr(content, 'text') and content.text:
                        input_text += content.text + "\n"
            input_content = input_text.strip()
        else:
            input_content = request.input
        
        response = await service.create_response(
            model=request.model,
            input_content=input_content,
            stream=request.stream,
            background=request.background,
            max_output_tokens=request.max_output_tokens,
            temperature=request.temperature,
            metadata=request.metadata
        )
        
        logger.info(f"Created response {response.id}")
        return response
        
    except Exception as e:
        logger.error(f"Error creating response: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get(
    "/responses/{response_id}", 
    response_model=Response,
    tags=["Responses"],
    summary="Get Response",
    description="Retrieve a specific response by ID with current status and content"
)
async def get_response(
    response_id: str = Path(..., description="Unique response identifier", example="resp_abc123def456"),
    service: AnnotationService = Depends(get_annotation_service)
) -> Response:
    """
    Retrieve a specific response by ID
    
    Args:
        response_id: ID of the response to retrieve
        service: Annotation service dependency
        
    Returns:
        Response object
        
    Raises:
        HTTPException: If response not found
    """
    response = service.get_response(response_id)
    if not response:
        raise HTTPException(status_code=404, detail="Response not found")
    
    return response


@app.get(
    "/responses", 
    response_model=List[Response],
    tags=["Responses"],
    summary="List Responses", 
    description="List responses with optional filtering by status and pagination"
)
async def list_responses(
    limit: int = Query(20, description="Maximum number of responses to return", ge=1, le=100),
    status: Optional[ResponseStatus] = Query(None, description="Filter responses by status"),
    service: AnnotationService = Depends(get_annotation_service)
) -> List[Response]:
    """
    List responses with optional filtering
    
    Args:
        limit: Maximum number of responses to return
        status: Optional status filter
        service: Annotation service dependency
        
    Returns:
        List of response objects
    """
    return service.list_responses(limit=limit, status=status)


@app.get(
    "/responses/{response_id}/stream",
    tags=["Streaming"],
    summary="Stream Response",
    description="Stream response content as Server-Sent Events (SSE) for real-time updates",
    responses={
        200: {
            "description": "Event stream with response content",
            "content": {
                "text/event-stream": {
                    "example": "data: {\"type\": \"response.start\", \"sequence_number\": 0}\n\ndata: {\"type\": \"response.output_text.delta\", \"delta\": \"Hello\"}\n\n"
                }
            }
        },
        404: {"description": "Response not found"}
    }
)
async def stream_response(
    response_id: str = Path(..., description="Unique response identifier", example="resp_abc123def456"),
    service: AnnotationService = Depends(get_annotation_service)
) -> StreamingResponse:
    """
    Stream response content as server-sent events
    
    This endpoint provides real-time streaming of response generation,
    including text deltas and annotation events.
    
    Args:
        response_id: ID of the response to stream
        service: Annotation service dependency
        
    Returns:
        StreamingResponse with server-sent events
    """
    response = service.get_response(response_id)
    if not response:
        raise HTTPException(status_code=404, detail="Response not found")
    
    async def generate_events():
        """Generate server-sent events for streaming"""
        try:
            async for event in service.stream_response(response_id):
                # Format as server-sent event
                event_data = {
                    "type": event.type.value,
                    "sequence_number": event.sequence_number,
                    "response_id": event.response_id
                }
                
                if event.delta:
                    event_data["delta"] = event.delta
                if event.content:
                    event_data["content"] = event.content
                if event.annotation:
                    event_data["annotation"] = event.annotation.dict()
                if event.error:
                    event_data["error"] = event.error
                if event.metadata:
                    event_data["metadata"] = event.metadata
                
                yield f"data: {json.dumps(event_data)}\n\n"
                
        except Exception as e:
            logger.error(f"Error streaming response {response_id}: {e}")
            error_event = {
                "type": "error",
                "sequence_number": -1,
                "response_id": response_id,
                "error": str(e)
            }
            yield f"data: {json.dumps(error_event)}\n\n"
    
    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control"
        }
    )


@app.post(
    "/responses/{response_id}/annotations",
    tags=["Annotations"],
    summary="Add Annotation",
    description="Add file annotation to existing response and trigger dynamic link rewriting",
    responses={
        200: {
            "description": "Annotation added successfully",
            "content": {
                "application/json": {
                    "example": {
                        "id": "ann_789xyz",
                        "container_id": "container_123",
                        "file_id": "file_456", 
                        "filename": "analysis.csv",
                        "download_url": "https://api.example.com/containers/container_123/files/file_456/content",
                        "file_size": 2048,
                        "mime_type": "text/csv"
                    }
                }
            }
        },
        404: {"description": "Response not found"},
        500: {"description": "Failed to add annotation"}
    }
)
async def add_annotation(
    response_id: str = Path(..., description="Unique response identifier", example="resp_abc123def456"),
    request: AnnotationRequest = ...,
    service: AnnotationService = Depends(get_annotation_service)
):
    """
    Add annotation to existing response
    
    This endpoint allows adding file annotations to responses after they're created,
    enabling the dynamic rewriting of placeholder links with actual download URLs.
    
    Args:
        response_id: ID of the response to annotate
        request: Annotation request data
        service: Annotation service dependency
        
    Returns:
        Created annotation object
    """
    try:
        annotation = await service.add_annotation(
            response_id=request.response_id,
            container_id=request.container_id,
            file_id=request.file_id,
            filename=request.filename,
            file_size=request.file_size,
            mime_type=request.mime_type
        )
        
        logger.info(f"Added annotation {annotation.id} to response {response_id}")
        return annotation
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error adding annotation to response {response_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post(
    "/responses/{response_id}/cancel",
    tags=["Response Management"],
    summary="Cancel Response",
    description="Cancel a background response that is currently queued or in progress"
)
async def cancel_response(
    response_id: str = Path(..., description="Unique response identifier", example="resp_abc123def456"),
    service: AnnotationService = Depends(get_annotation_service)
):
    """
    Cancel a background response
    
    Args:
        response_id: ID of the response to cancel
        service: Annotation service dependency
        
    Returns:
        Cancellation status
    """
    success = await service.cancel_response(response_id)
    if not success:
        raise HTTPException(status_code=404, detail="Response not found or cannot be cancelled")
    
    return {"status": "cancelled", "response_id": response_id}


@app.delete(
    "/responses/{response_id}",
    tags=["Response Management"],
    summary="Delete Response", 
    description="Permanently delete a response and all associated data"
)
async def delete_response(
    response_id: str = Path(..., description="Unique response identifier", example="resp_abc123def456"),
    service: AnnotationService = Depends(get_annotation_service)
):
    """
    Delete a response
    
    Args:
        response_id: ID of the response to delete
        service: Annotation service dependency
        
    Returns:
        Deletion status
    """
    success = service.delete_response(response_id)
    if not success:
        raise HTTPException(status_code=404, detail="Response not found")
    
    return {"status": "deleted", "response_id": response_id}


@app.get(
    "/containers/{container_id}/files/{file_id}/content",
    tags=["File Management"],
    summary="Get File Download URL",
    description="Generate secure download URL for file content stored in containers",
    responses={
        200: {
            "description": "Download URL generated successfully",
            "content": {
                "application/json": {
                    "example": {
                        "download_url": "https://api.example.com/containers/container_123/files/file_456/content",
                        "container_id": "container_123",
                        "file_id": "file_456",
                        "filename": "analysis.csv",
                        "expires_at": "2025-09-10T20:20:00Z"
                    }
                }
            }
        }
    }
)
async def get_file_content(
    container_id: str = Path(..., description="Container identifier", example="container_123"),
    file_id: str = Path(..., description="File identifier within container", example="file_456"),
    filename: Optional[str] = Query(None, description="Optional filename for content disposition"),
    service: AnnotationService = Depends(get_annotation_service)
):
    """
    Get file download URL or redirect to file content
    
    This endpoint simulates the file download functionality that would be
    used by the dynamically rewritten links in annotations.
    
    Args:
        container_id: Container ID where file is stored
        file_id: File ID within the container
        filename: Optional filename for content disposition
        service: Annotation service dependency
        
    Returns:
        File download URL or redirect response
    """
    try:
        # In a real implementation, this would:
        # 1. Validate container and file access
        # 2. Generate signed URL with expiration
        # 3. Handle authentication and authorization
        # 4. Stream file content or redirect to storage
        
        download_url = service.generate_download_url(container_id, file_id, filename or "file")
        
        return {
            "download_url": download_url,
            "container_id": container_id,
            "file_id": file_id,
            "filename": filename,
            "expires_at": None  # Would include expiration in real implementation
        }
        
    except Exception as e:
        logger.error(f"Error generating download URL for {container_id}/{file_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get(
    "/health",
    tags=["System"],
    summary="Health Check",
    description="Check API health status and basic system information"
)
async def health_check():
    """Health check endpoint for monitoring and load balancers"""
    return {
        "status": "healthy",
        "service": "streaming-annotations-api",
        "version": "1.0.0",
        "timestamp": "2025-09-10T19:20:00Z",
        "uptime": "running",
        "features": {
            "streaming": "available",
            "annotations": "available", 
            "background_tasks": "available"
        }
    }


# Error handlers
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}")
    return HTTPException(status_code=500, detail="Internal server error")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
