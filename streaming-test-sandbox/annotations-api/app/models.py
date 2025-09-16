from typing import Dict, List, Optional, AsyncGenerator, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid
from enum import Enum


class ResponseStatus(str, Enum):
    """Response processing status"""
    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MessageRole(str, Enum):
    """Message role in conversation"""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ContentType(str, Enum):
    """Content types for messages"""
    TEXT = "text"
    IMAGE = "image"
    FILE = "file"
    ANNOTATION = "annotation"


class EventType(str, Enum):
    """Event types for streaming"""
    RESPONSE_START = "response.start"
    RESPONSE_OUTPUT_TEXT_DELTA = "response.output_text.delta"
    RESPONSE_OUTPUT_TEXT_DONE = "response.output_text.done"
    RESPONSE_ANNOTATION = "response.annotation"
    RESPONSE_DONE = "response.done"
    ERROR = "error"


class PlaceholderLink(BaseModel):
    """Represents a placeholder link in the content"""
    placeholder: str = Field(..., description="The sandbox:// placeholder URL")
    filename: str = Field(..., description="Extracted filename from placeholder")
    position: int = Field(..., description="Position in the text where link appears")
    annotation_id: Optional[str] = Field(None, description="Associated annotation ID when available")


class Annotation(BaseModel):
    """File annotation with container and file information"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    container_id: str = Field(..., description="Container ID where file is stored")
    file_id: str = Field(..., description="File ID within the container")
    filename: str = Field(..., description="Original filename")
    file_size: Optional[int] = Field(None, description="File size in bytes")
    mime_type: Optional[str] = Field(None, description="MIME type of the file")
    download_url: Optional[str] = Field(None, description="Generated download URL")
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Content(BaseModel):
    """Content within a message"""
    type: ContentType
    text: Optional[str] = None
    annotations: List[Annotation] = Field(default_factory=list)


class Message(BaseModel):
    """Message in the conversation"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    role: MessageRole
    content: List[Content] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Usage(BaseModel):
    """Token usage information"""
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class Response(BaseModel):
    """Complete response object following OpenAI Responses API format"""
    id: str = Field(
        default_factory=lambda: f"resp_{uuid.uuid4().hex}",
        description="Unique response identifier"
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when response was created"
    )
    status: ResponseStatus = Field(
        ResponseStatus.QUEUED,
        description="Current response processing status"
    )
    model: str = Field(
        ...,
        description="Model used for generating this response",
        example="gpt-4o"
    )
    input: List[Message] = Field(
        default_factory=list,
        description="Input messages that generated this response"
    )
    output: List[Message] = Field(
        default_factory=list,
        description="Generated output messages"
    )
    usage: Optional[Usage] = Field(
        None,
        description="Token usage statistics"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional response metadata"
    )
    error: Optional[str] = Field(
        None,
        description="Error message if processing failed"
    )
    placeholder_links: List[PlaceholderLink] = Field(
        default_factory=list,
        description="Detected placeholder links in the response"
    )
    annotations: List[Annotation] = Field(
        default_factory=list,
        description="File annotations associated with this response"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "resp_123abc456def",
                "status": "completed",
                "model": "gpt-4o",
                "input": [
                    {
                        "role": "user",
                        "content": [{"type": "text", "text": "Generate [Report](sandbox:/mnt/data/sales_report.csv)"}]
                    }
                ],
                "output": [
                    {
                        "role": "assistant", 
                        "content": [{"type": "text", "text": "I've generated your sales report: [Report](sandbox:/mnt/data/sales_report.csv)"}]
                    }
                ],
                "usage": {"input_tokens": 45, "output_tokens": 78, "total_tokens": 123},
                "placeholder_links": [
                    {
                        "original_text": "[Report](sandbox:/mnt/data/sales_report.csv)",
                        "filename": "sales_report.csv",
                        "position": 35,
                        "annotation_id": "ann_789def456"
                    }
                ],
                "annotations": [
                    {
                        "id": "ann_789def456",
                        "container_id": "container_123",
                        "file_id": "file_456",
                        "filename": "sales_report.csv",
                        "file_size": 15648,
                        "mime_type": "text/csv"
                    }
                ]
            }
        }


class StreamingEvent(BaseModel):
    """Streaming event for SSE"""
    type: EventType
    sequence_number: int
    response_id: str
    delta: Optional[str] = None
    content: Optional[str] = None
    annotation: Optional[Annotation] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CreateResponseRequest(BaseModel):
    """Request to create a new response"""
    model: str = Field(
        ..., 
        description="Model to use for generating response",
        example="gpt-4o",
        min_length=1
    )
    input: str | List[Message] = Field(
        ..., 
        description="Input message(s) or text prompt",
        example="Generate an analysis report with data files"
    )
    stream: bool = Field(
        False, 
        description="Whether to stream the response using Server-Sent Events"
    )
    background: bool = Field(
        False, 
        description="Whether to process the request in background mode"
    )
    max_output_tokens: Optional[int] = Field(
        None, 
        description="Maximum number of tokens to generate",
        ge=1,
        le=16384
    )
    temperature: float = Field(
        1.0, 
        description="Sampling temperature for response generation",
        ge=0.0,
        le=2.0
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata for the request"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "model": "gpt-4o",
                "input": "I need to analyze sales data and generate: [Report](sandbox:/mnt/data/sales_report.csv) and [Chart](sandbox:/mnt/data/sales_chart.png)",
                "stream": True,
                "background": False,
                "temperature": 0.7,
                "metadata": {
                    "user_id": "user_123",
                    "session_id": "session_456"
                }
            }
        }


class AnnotationRequest(BaseModel):
    """Request to add annotation to existing response"""
    response_id: str = Field(
        ..., 
        description="Target response ID to annotate",
        example="resp_123abc456def"
    )
    container_id: str = Field(
        ..., 
        description="Container ID where file is stored",
        example="container_789xyz"
    )
    file_id: str = Field(
        ..., 
        description="Unique file identifier within container",
        example="file_456def123"
    )
    filename: str = Field(
        ..., 
        description="Original filename",
        example="sales_report.csv"
    )
    file_size: Optional[int] = Field(
        None, 
        description="File size in bytes",
        example=15648,
        ge=0
    )
    mime_type: Optional[str] = Field(
        None, 
        description="MIME type of the file",
        example="text/csv"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "response_id": "resp_123abc456def",
                "container_id": "container_789xyz",
                "file_id": "file_456def123",
                "filename": "sales_report.csv",
                "file_size": 15648,
                "mime_type": "text/csv"
            }
        }


class FileDownloadRequest(BaseModel):
    """Request for file download URL"""
    container_id: str = Field(
        ..., 
        description="Container ID where file is stored",
        example="container_789xyz"
    )
    file_id: str = Field(
        ..., 
        description="Unique file identifier within container",
        example="file_456def123"
    )
    filename: Optional[str] = Field(
        None, 
        description="Optional filename for the download",
        example="sales_report.csv"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "container_id": "container_789xyz",
                "file_id": "file_456def123",
                "filename": "sales_report.csv"
            }
        }
