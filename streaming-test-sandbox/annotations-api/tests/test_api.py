"""
Test suite for the Streaming Annotations API

Comprehensive tests covering all endpoints and functionality:
- Response creation and management
- Streaming functionality
- Annotation processing
- File download URLs
- Error handling
"""

import pytest
import asyncio
import json
from typing import AsyncGenerator
from httpx import AsyncClient
from fastapi.testclient import TestClient

from app.main import app
from app.models import ResponseStatus, EventType
from app.services import AnnotationService


class TestStreamingAnnotationsAPI:
    """Test suite for the main API endpoints"""
    
    @pytest.fixture
    def client(self):
        """Test client fixture"""
        return TestClient(app)
    
    @pytest.fixture
    async def async_client(self):
        """Async test client fixture"""
        async with AsyncClient(app=app, base_url="http://test") as ac:
            yield ac
    
    def test_root_endpoint(self, client):
        """Test the root endpoint returns API information"""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Streaming Annotations API"
        assert "endpoints" in data
        assert "create_response" in data["endpoints"]
    
    def test_health_check(self, client):
        """Test health check endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "streaming-annotations-api"
    
    def test_create_response_basic(self, client):
        """Test basic response creation"""
        request_data = {
            "model": "gpt-4o",
            "input": "Generate a test report with some files",
            "stream": False,
            "background": False
        }
        
        response = client.post("/responses", json=request_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["model"] == "gpt-4o"
        assert data["status"] == "completed"
        assert data["id"].startswith("resp_")
        assert len(data["output"]) > 0
        assert data["usage"]["total_tokens"] > 0
    
    def test_create_response_background(self, client):
        """Test background response creation"""
        request_data = {
            "model": "gpt-4o",
            "input": "Generate a complex analysis",
            "stream": False,
            "background": True
        }
        
        response = client.post("/responses", json=request_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["model"] == "gpt-4o"
        # Background responses start as queued
        assert data["status"] in ["queued", "in_progress", "completed"]
    
    def test_get_response(self, client):
        """Test retrieving a specific response"""
        # First create a response
        create_response = client.post("/responses", json={
            "model": "gpt-4o",
            "input": "Test input",
            "stream": False
        })
        response_id = create_response.json()["id"]
        
        # Then retrieve it
        get_response = client.get(f"/responses/{response_id}")
        assert get_response.status_code == 200
        
        data = get_response.json()
        assert data["id"] == response_id
        assert data["model"] == "gpt-4o"
    
    def test_get_nonexistent_response(self, client):
        """Test retrieving a non-existent response returns 404"""
        response = client.get("/responses/nonexistent_id")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    def test_list_responses(self, client):
        """Test listing responses"""
        # Create a few responses
        for i in range(3):
            client.post("/responses", json={
                "model": "gpt-4o",
                "input": f"Test input {i}",
                "stream": False
            })
        
        # List responses
        response = client.get("/responses")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 3
        
        # Check they're sorted by creation time (newest first)
        if len(data) > 1:
            assert data[0]["created_at"] >= data[1]["created_at"]
    
    def test_list_responses_with_filters(self, client):
        """Test listing responses with status filter"""
        response = client.get("/responses?limit=10&status=completed")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        # All returned responses should have completed status
        for resp in data:
            assert resp["status"] == "completed"
    
    @pytest.mark.asyncio
    async def test_stream_response(self, async_client):
        """Test streaming response functionality"""
        # Create a response first
        create_response = await async_client.post("/responses", json={
            "model": "gpt-4o",
            "input": "Generate a report with files",
            "stream": True
        })
        response_id = create_response.json()["id"]
        
        # Stream the response
        async with async_client.stream("GET", f"/responses/{response_id}/stream") as response:
            assert response.status_code == 200
            assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
            
            events = []
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    event_data = json.loads(line[6:])  # Remove "data: " prefix
                    events.append(event_data)
            
            # Verify we received expected events
            assert len(events) > 0
            assert events[0]["type"] == "response.start"
            assert events[-1]["type"] == "response.done"
            
            # Check for text delta events
            text_deltas = [e for e in events if e["type"] == "response.output_text.delta"]
            assert len(text_deltas) > 0
    
    def test_add_annotation(self, client):
        """Test adding annotation to response"""
        # Create a response first
        create_response = client.post("/responses", json={
            "model": "gpt-4o",
            "input": "Generate analysis with data file: [Report](sandbox:/mnt/data/analysis.csv)",
            "stream": False
        })
        response_id = create_response.json()["id"]
        
        # Add annotation
        annotation_request = {
            "response_id": response_id,
            "container_id": "container_123",
            "file_id": "file_456",
            "filename": "analysis.csv",
            "file_size": 1024,
            "mime_type": "text/csv"
        }
        
        annotation_response = client.post(f"/responses/{response_id}/annotations", json=annotation_request)
        assert annotation_response.status_code == 200
        
        annotation_data = annotation_response.json()
        assert annotation_data["filename"] == "analysis.csv"
        assert annotation_data["container_id"] == "container_123"
        assert annotation_data["download_url"] is not None
        
        # Verify the response was updated with the annotation
        updated_response = client.get(f"/responses/{response_id}")
        updated_data = updated_response.json()
        assert len(updated_data["annotations"]) == 1
        
        # Check that placeholder link was rewritten
        output_text = updated_data["output"][0]["content"][0]["text"]
        assert "sandbox:/mnt/data/" not in output_text
        assert "https://api.example.com" in output_text
    
    def test_cancel_response(self, client):
        """Test cancelling a background response"""
        # Create a background response
        create_response = client.post("/responses", json={
            "model": "gpt-4o",
            "input": "Long running task",
            "background": True
        })
        response_id = create_response.json()["id"]
        
        # Cancel it
        cancel_response = client.post(f"/responses/{response_id}/cancel")
        assert cancel_response.status_code == 200
        
        cancel_data = cancel_response.json()
        assert cancel_data["status"] == "cancelled"
        assert cancel_data["response_id"] == response_id
    
    def test_delete_response(self, client):
        """Test deleting a response"""
        # Create a response
        create_response = client.post("/responses", json={
            "model": "gpt-4o",
            "input": "Test input",
            "stream": False
        })
        response_id = create_response.json()["id"]
        
        # Delete it
        delete_response = client.delete(f"/responses/{response_id}")
        assert delete_response.status_code == 200
        
        delete_data = delete_response.json()
        assert delete_data["status"] == "deleted"
        assert delete_data["response_id"] == response_id
        
        # Verify it's gone
        get_response = client.get(f"/responses/{response_id}")
        assert get_response.status_code == 404
    
    def test_get_file_content(self, client):
        """Test file download URL generation"""
        response = client.get("/containers/container_123/files/file_456/content?filename=test.csv")
        assert response.status_code == 200
        
        data = response.json()
        assert data["container_id"] == "container_123"
        assert data["file_id"] == "file_456"
        assert data["filename"] == "test.csv"
        assert data["download_url"].startswith("https://api.example.com")


class TestAnnotationService:
    """Test suite for the AnnotationService class"""
    
    @pytest.fixture
    def service(self):
        """AnnotationService fixture"""
        return AnnotationService()
    
    def test_detect_placeholder_links(self, service):
        """Test placeholder link detection"""
        text = "Here's your report: [Analysis](sandbox:/mnt/data/analysis.csv) and [Chart](sandbox:/mnt/data/chart.png)"
        
        links = service.detect_placeholder_links(text)
        assert len(links) == 2
        
        assert links[0].filename == "analysis.csv"
        assert links[0].placeholder == "[Analysis](sandbox:/mnt/data/analysis.csv)"
        
        assert links[1].filename == "chart.png"
        assert links[1].placeholder == "[Chart](sandbox:/mnt/data/chart.png)"
    
    def test_detect_no_placeholder_links(self, service):
        """Test detection when no placeholder links exist"""
        text = "This is regular text with [normal link](https://example.com)"
        
        links = service.detect_placeholder_links(text)
        assert len(links) == 0
    
    def test_rewrite_content_with_annotations(self, service):
        """Test content rewriting with annotations"""
        from app.models import Annotation
        
        content = "Download: [Report](sandbox:/mnt/data/report.pdf)"
        annotations = [
            Annotation(
                container_id="container_123",
                file_id="file_456",
                filename="report.pdf",
                download_url="https://api.example.com/containers/container_123/files/file_456/content"
            )
        ]
        
        rewritten = service.rewrite_content_with_annotations(content, annotations)
        assert "sandbox:/mnt/data/" not in rewritten
        assert "https://api.example.com" in rewritten
        assert "[Report](https://api.example.com/containers/container_123/files/file_456/content)" in rewritten
    
    def test_generate_download_url(self, service):
        """Test download URL generation"""
        url = service.generate_download_url("container_123", "file_456", "test.txt")
        expected = "https://api.example.com/containers/container_123/files/file_456/content"
        assert url == expected
    
    @pytest.mark.asyncio
    async def test_create_response(self, service):
        """Test response creation"""
        response = await service.create_response(
            model="gpt-4o",
            input_content="Generate a test file",
            stream=False,
            background=False
        )
        
        assert response.model == "gpt-4o"
        assert response.status == ResponseStatus.COMPLETED
        assert len(response.output) > 0
        assert response.usage.total_tokens > 0
    
    @pytest.mark.asyncio
    async def test_add_annotation(self, service):
        """Test adding annotation to response"""
        # Create response first
        response = await service.create_response(
            model="gpt-4o",
            input_content="Generate report: [Data](sandbox:/mnt/data/data.csv)",
            stream=False
        )
        
        # Add annotation
        annotation = await service.add_annotation(
            response_id=response.id,
            container_id="container_123",
            file_id="file_456",
            filename="data.csv"
        )
        
        assert annotation.filename == "data.csv"
        assert annotation.container_id == "container_123"
        assert annotation.download_url is not None
        
        # Check that response was updated
        updated_response = service.get_response(response.id)
        assert len(updated_response.annotations) == 1
        
        # Verify placeholder was rewritten
        output_text = updated_response.output[0].content[0].text
        assert "sandbox:/mnt/data/" not in output_text
    
    @pytest.mark.asyncio
    async def test_stream_response(self, service):
        """Test response streaming"""
        # Create response first
        response = await service.create_response(
            model="gpt-4o",
            input_content="Generate streaming test",
            stream=True
        )
        
        events = []
        async for event in service.stream_response(response.id):
            events.append(event)
        
        assert len(events) > 0
        assert events[0].type == EventType.RESPONSE_START
        assert events[-1].type == EventType.RESPONSE_DONE
        
        # Check for text delta events
        delta_events = [e for e in events if e.type == EventType.RESPONSE_OUTPUT_TEXT_DELTA]
        assert len(delta_events) > 0
    
    def test_list_responses(self, service):
        """Test listing responses"""
        # The service starts empty
        responses = service.list_responses()
        initial_count = len(responses)
        
        # We can't easily test async creation in sync test,
        # but we can test the filtering logic
        responses_with_filter = service.list_responses(status=ResponseStatus.COMPLETED)
        assert isinstance(responses_with_filter, list)
    
    @pytest.mark.asyncio
    async def test_cancel_response(self, service):
        """Test cancelling response"""
        # Create background response
        response = await service.create_response(
            model="gpt-4o",
            input_content="Background task",
            background=True
        )
        
        # Give it a moment to start
        await asyncio.sleep(0.1)
        
        # Cancel it
        success = await service.cancel_response(response.id)
        assert success is True
        
        # Check status
        updated_response = service.get_response(response.id)
        assert updated_response.status == ResponseStatus.CANCELLED
    
    def test_delete_response(self, service):
        """Test deleting response"""
        # We need to add a response to the service manually for this test
        from app.models import Response
        
        test_response = Response(model="gpt-4o")
        service.responses[test_response.id] = test_response
        
        # Delete it
        success = service.delete_response(test_response.id)
        assert success is True
        
        # Verify it's gone
        assert service.get_response(test_response.id) is None


class TestErrorHandling:
    """Test suite for error handling scenarios"""
    
    @pytest.fixture
    def client(self):
        """Test client fixture"""
        return TestClient(app)
    
    def test_invalid_response_id(self, client):
        """Test handling of invalid response IDs"""
        response = client.get("/responses/invalid_id")
        assert response.status_code == 404
    
    def test_add_annotation_to_nonexistent_response(self, client):
        """Test adding annotation to non-existent response"""
        annotation_request = {
            "response_id": "nonexistent",
            "container_id": "container_123",
            "file_id": "file_456",
            "filename": "test.txt"
        }
        
        response = client.post("/responses/nonexistent/annotations", json=annotation_request)
        assert response.status_code == 404
    
    def test_cancel_nonexistent_response(self, client):
        """Test cancelling non-existent response"""
        response = client.post("/responses/nonexistent/cancel")
        assert response.status_code == 404
    
    def test_delete_nonexistent_response(self, client):
        """Test deleting non-existent response"""
        response = client.delete("/responses/nonexistent")
        assert response.status_code == 404


# Integration tests
class TestIntegrationScenarios:
    """End-to-end integration test scenarios"""
    
    @pytest.fixture
    def client(self):
        """Test client fixture"""
        return TestClient(app)
    
    def test_complete_annotation_workflow(self, client):
        """Test complete workflow: create response -> stream -> add annotation -> verify rewrite"""
        # Step 1: Create response with placeholder links
        create_response = client.post("/responses", json={
            "model": "gpt-4o",
            "input": "Create analysis files",
            "stream": False
        })
        assert create_response.status_code == 200
        response_id = create_response.json()["id"]
        
        # Step 2: Verify placeholder links were detected
        response_data = create_response.json()
        assert len(response_data["placeholder_links"]) > 0
        
        # Step 3: Add annotation for detected file
        placeholder_filename = response_data["placeholder_links"][0]["filename"]
        annotation_request = {
            "response_id": response_id,
            "container_id": "integration_container",
            "file_id": "integration_file",
            "filename": placeholder_filename,
            "file_size": 2048,
            "mime_type": "text/csv"
        }
        
        annotation_response = client.post(f"/responses/{response_id}/annotations", json=annotation_request)
        assert annotation_response.status_code == 200
        
        # Step 4: Verify the placeholder was rewritten
        updated_response = client.get(f"/responses/{response_id}")
        updated_data = updated_response.json()
        
        output_text = updated_data["output"][0]["content"][0]["text"]
        assert "sandbox:/mnt/data/" not in output_text
        assert "integration_container" in output_text
        assert "integration_file" in output_text
        
        # Step 5: Test file download URL
        file_response = client.get(f"/containers/integration_container/files/integration_file/content")
        assert file_response.status_code == 200
        file_data = file_response.json()
        assert file_data["container_id"] == "integration_container"
        assert file_data["file_id"] == "integration_file"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
