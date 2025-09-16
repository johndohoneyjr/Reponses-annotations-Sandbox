"""
Streaming Annotation Service - Core Business Logic

This module implements the core streaming annotation functionality including:
- Placeholder link detection and tracking
- Asynchronous annotation processing
- Dynamic link rewriting
- Container and file management
"""

import re
import asyncio
import logging
from typing import Dict, List, Optional, AsyncGenerator, Tuple
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from app.models import (
    Response, StreamingEvent, Annotation, PlaceholderLink,
    ResponseStatus, EventType, Content, ContentType, Message, MessageRole, Usage
)

logger = logging.getLogger(__name__)


class AnnotationService:
    """Core service for managing streaming annotations and placeholder links"""
    
    def __init__(self):
        self.responses: Dict[str, Response] = {}
        self.placeholder_regex = re.compile(r"\[([^\]]+)\]\(sandbox:/mnt/data/([^)]+)\)")
        self.background_tasks: Dict[str, asyncio.Task] = {}
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    def detect_placeholder_links(self, text: str) -> List[PlaceholderLink]:
        """
        Detect sandbox:// placeholder links in text content
        
        Uses regex to find markdown-style links with sandbox:// protocol:
        [display_text](sandbox:/mnt/data/filename.ext)
        
        Args:
            text: Text content to scan for placeholder links
            
        Returns:
            List of detected placeholder links with position information
        """
        links = []
        for match in self.placeholder_regex.finditer(text):
            placeholder = match.group(0)
            filename = match.group(2)
            position = match.start()
            
            link = PlaceholderLink(
                placeholder=placeholder,
                filename=filename,
                position=position
            )
            links.append(link)
            
        logger.info(f"Detected {len(links)} placeholder links in text")
        return links
    
    def rewrite_content_with_annotations(self, content: str, annotations: List[Annotation]) -> str:
        """
        Dynamically rewrite placeholder links with actual download URLs
        
        Args:
            content: Original content with placeholder links
            annotations: List of annotations with download URLs
            
        Returns:
            Content with placeholder links replaced by actual URLs
        """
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
                logger.info(f"Rewritten placeholder {placeholder} -> {new_link}")
        
        return rewritten_content
    
    def generate_download_url(self, container_id: str, file_id: str, filename: str) -> str:
        """
        Generate download URL for a file in a container
        
        In a real implementation, this would:
        1. Validate container and file existence
        2. Generate signed URLs with expiration
        3. Handle authentication and authorization
        
        Args:
            container_id: Container identifier
            file_id: File identifier within container
            filename: Original filename
            
        Returns:
            Download URL for the file
        """
        # Simulate URL generation - in production this would be more complex
        base_url = "https://api.example.com"  # This should come from config
        return f"{base_url}/containers/{container_id}/files/{file_id}/content"
    
    async def create_response(
        self, 
        model: str, 
        input_content: str, 
        stream: bool = False,
        background: bool = False,
        **kwargs
    ) -> Response:
        """
        Create a new response and start processing
        
        Args:
            model: Model identifier for response generation
            input_content: Input content/prompt
            stream: Whether response should be streamed
            background: Whether to process in background
            **kwargs: Additional parameters
            
        Returns:
            Response object with initial state
        """
        response = Response(
            model=model,
            status=ResponseStatus.QUEUED,
            input=[Message(role=MessageRole.USER, content=[Content(type=ContentType.TEXT, text=input_content)])],
            metadata={
                "stream": stream,
                "background": background,
                **kwargs
            }
        )
        
        self.responses[response.id] = response
        
        # Start processing (simulate async processing)
        if background:
            task = asyncio.create_task(self._process_response_background(response.id))
            self.background_tasks[response.id] = task
        else:
            await self._process_response(response.id)
        
        logger.info(f"Created response {response.id} with model {model}")
        return response
    
    async def _process_response(self, response_id: str) -> None:
        """
        Process a response synchronously
        
        Args:
            response_id: ID of the response to process
        """
        response = self.responses.get(response_id)
        if not response:
            logger.error(f"Response {response_id} not found")
            return
        
        try:
            response.status = ResponseStatus.IN_PROGRESS
            
            # Simulate text generation with placeholder links
            generated_text = await self._simulate_text_generation(response)
            
            # Detect placeholder links
            placeholder_links = self.detect_placeholder_links(generated_text)
            response.placeholder_links = placeholder_links
            
            # Create response message
            output_message = Message(
                role=MessageRole.ASSISTANT,
                content=[Content(
                    type=ContentType.TEXT,
                    text=generated_text
                )]
            )
            response.output = [output_message]
            
            # Simulate usage
            response.usage = Usage(
                input_tokens=len(response.input[0].content[0].text.split()) if response.input else 0,
                output_tokens=len(generated_text.split()),
                total_tokens=0
            )
            response.usage.total_tokens = response.usage.input_tokens + response.usage.output_tokens
            
            response.status = ResponseStatus.COMPLETED
            logger.info(f"Completed processing response {response_id}")
            
        except Exception as e:
            logger.error(f"Error processing response {response_id}: {e}")
            response.status = ResponseStatus.FAILED
            response.error = str(e)
    
    async def _process_response_background(self, response_id: str) -> None:
        """
        Process a response in background mode
        
        Args:
            response_id: ID of the response to process
        """
        # Add artificial delay for background processing
        await asyncio.sleep(1)
        await self._process_response(response_id)
    
    async def _simulate_text_generation(self, response: Response) -> str:
        """
        Simulate text generation with placeholder links
        
        In a real implementation, this would interface with the actual LLM.
        
        Args:
            response: Response object being processed
            
        Returns:
            Generated text content with placeholder links
        """
        # Simulate processing delay
        await asyncio.sleep(0.5)
        
        # Generate sample text with placeholder links
        sample_texts = [
            "I've generated a data analysis report for you. You can download it here: [Weather Analysis Report](sandbox:/mnt/data/weather_analysis.csv)",
            "Here's your processed data visualization: [Sales Chart](sandbox:/mnt/data/sales_chart.png) and the raw data: [Sales Data](sandbox:/mnt/data/sales_raw.xlsx)",
            "I've created multiple files for your project: [README](sandbox:/mnt/data/README.md), [Configuration](sandbox:/mnt/data/config.json), and [Results](sandbox:/mnt/data/results.txt)"
        ]
        
        import random
        return random.choice(sample_texts)
    
    async def stream_response(self, response_id: str) -> AsyncGenerator[StreamingEvent, None]:
        """
        Stream response content as server-sent events
        
        Args:
            response_id: ID of the response to stream
            
        Yields:
            StreamingEvent objects for each piece of content
        """
        response = self.responses.get(response_id)
        if not response:
            yield StreamingEvent(
                type=EventType.ERROR,
                sequence_number=0,
                response_id=response_id,
                error="Response not found"
            )
            return
        
        sequence_number = 0
        
        # Start event
        yield StreamingEvent(
            type=EventType.RESPONSE_START,
            sequence_number=sequence_number,
            response_id=response_id
        )
        sequence_number += 1
        
        # Wait for processing to begin
        while response.status == ResponseStatus.QUEUED:
            await asyncio.sleep(0.1)
        
        if response.status == ResponseStatus.FAILED:
            yield StreamingEvent(
                type=EventType.ERROR,
                sequence_number=sequence_number,
                response_id=response_id,
                error=response.error
            )
            return
        
        # Stream text content
        if response.output and response.output[0].content:
            text_content = response.output[0].content[0].text
            if text_content:
                # Simulate streaming by sending chunks
                chunk_size = 10
                for i in range(0, len(text_content), chunk_size):
                    chunk = text_content[i:i+chunk_size]
                    yield StreamingEvent(
                        type=EventType.RESPONSE_OUTPUT_TEXT_DELTA,
                        sequence_number=sequence_number,
                        response_id=response_id,
                        delta=chunk
                    )
                    sequence_number += 1
                    await asyncio.sleep(0.05)  # Simulate streaming delay
                
                # Text done event
                yield StreamingEvent(
                    type=EventType.RESPONSE_OUTPUT_TEXT_DONE,
                    sequence_number=sequence_number,
                    response_id=response_id,
                    content=text_content
                )
                sequence_number += 1
        
        # Stream annotations (if any)
        for annotation in response.annotations:
            yield StreamingEvent(
                type=EventType.RESPONSE_ANNOTATION,
                sequence_number=sequence_number,
                response_id=response_id,
                annotation=annotation
            )
            sequence_number += 1
        
        # Done event
        yield StreamingEvent(
            type=EventType.RESPONSE_DONE,
            sequence_number=sequence_number,
            response_id=response_id
        )
    
    async def add_annotation(
        self,
        response_id: str,
        container_id: str,
        file_id: str,
        filename: str,
        file_size: Optional[int] = None,
        mime_type: Optional[str] = None
    ) -> Annotation:
        """
        Add annotation to existing response and update placeholder links
        
        Args:
            response_id: ID of the response to annotate
            container_id: Container ID where file is stored
            file_id: File ID within the container
            filename: Original filename
            file_size: Optional file size in bytes
            mime_type: Optional MIME type
            
        Returns:
            Created annotation object
            
        Raises:
            ValueError: If response not found
        """
        response = self.responses.get(response_id)
        if not response:
            raise ValueError(f"Response {response_id} not found")
        
        # Generate download URL
        download_url = self.generate_download_url(container_id, file_id, filename)
        
        # Create annotation
        annotation = Annotation(
            container_id=container_id,
            file_id=file_id,
            filename=filename,
            file_size=file_size,
            mime_type=mime_type,
            download_url=download_url
        )
        
        response.annotations.append(annotation)
        
        # Update placeholder links with annotation ID
        for link in response.placeholder_links:
            if link.filename == filename:
                link.annotation_id = annotation.id
        
        # Rewrite content in output messages
        if response.output:
            for message in response.output:
                for content in message.content:
                    if content.type == ContentType.TEXT and content.text:
                        content.text = self.rewrite_content_with_annotations(
                            content.text, 
                            [annotation]
                        )
        
        logger.info(f"Added annotation {annotation.id} to response {response_id}")
        return annotation
    
    def get_response(self, response_id: str) -> Optional[Response]:
        """
        Retrieve response by ID
        
        Args:
            response_id: ID of the response to retrieve
            
        Returns:
            Response object if found, None otherwise
        """
        return self.responses.get(response_id)
    
    def list_responses(self, limit: int = 20, status: Optional[ResponseStatus] = None) -> List[Response]:
        """
        List responses with optional filtering
        
        Args:
            limit: Maximum number of responses to return
            status: Optional status filter
            
        Returns:
            List of response objects
        """
        responses = list(self.responses.values())
        
        if status:
            responses = [r for r in responses if r.status == status]
        
        # Sort by creation time (newest first)
        responses.sort(key=lambda r: r.created_at, reverse=True)
        
        return responses[:limit]
    
    async def cancel_response(self, response_id: str) -> bool:
        """
        Cancel a background response
        
        Args:
            response_id: ID of the response to cancel
            
        Returns:
            True if cancelled successfully, False otherwise
        """
        response = self.responses.get(response_id)
        if not response:
            return False
        
        if response_id in self.background_tasks:
            task = self.background_tasks[response_id]
            task.cancel()
            del self.background_tasks[response_id]
        
        if response.status in [ResponseStatus.QUEUED, ResponseStatus.IN_PROGRESS]:
            response.status = ResponseStatus.CANCELLED
            logger.info(f"Cancelled response {response_id}")
            return True
        
        return False
    
    def delete_response(self, response_id: str) -> bool:
        """
        Delete a response
        
        Args:
            response_id: ID of the response to delete
            
        Returns:
            True if deleted successfully, False if not found
        """
        if response_id in self.responses:
            # Cancel background task if exists
            if response_id in self.background_tasks:
                task = self.background_tasks[response_id]
                task.cancel()
                del self.background_tasks[response_id]
            
            del self.responses[response_id]
            logger.info(f"Deleted response {response_id}")
            return True
        
        return False
