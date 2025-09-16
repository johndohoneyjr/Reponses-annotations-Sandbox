#!/usr/bin/env python3
"""
Example client demonstrating Streaming Annotations API usage

This script shows how to:
1. Create streaming responses
2. Handle server-sent events
3. Add annotations dynamically
4. Process placeholder link updates
"""

import asyncio
import aiohttp
import json
import time
from typing import AsyncGenerator


class StreamingAnnotationsClient:
    """Client for interacting with Streaming Annotations API"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def create_response(self, model: str, input_text: str, stream: bool = False, background: bool = False) -> dict:
        """Create a new response"""
        payload = {
            "model": model,
            "input": input_text,
            "stream": stream,
            "background": background
        }
        
        async with self.session.post(f"{self.base_url}/responses", json=payload) as response:
            response.raise_for_status()
            return await response.json()
    
    async def get_response(self, response_id: str) -> dict:
        """Get response by ID"""
        async with self.session.get(f"{self.base_url}/responses/{response_id}") as response:
            response.raise_for_status()
            return await response.json()
    
    async def stream_response(self, response_id: str) -> AsyncGenerator[dict, None]:
        """Stream response events"""
        async with self.session.get(f"{self.base_url}/responses/{response_id}/stream") as response:
            response.raise_for_status()
            
            async for line in response.content:
                line = line.decode().strip()
                if line.startswith("data: "):
                    try:
                        event_data = json.loads(line[6:])
                        yield event_data
                    except json.JSONDecodeError:
                        continue
    
    async def add_annotation(self, response_id: str, container_id: str, file_id: str, filename: str) -> dict:
        """Add annotation to response"""
        payload = {
            "response_id": response_id,
            "container_id": container_id,
            "file_id": file_id,
            "filename": filename,
            "file_size": 1024,
            "mime_type": "text/csv"
        }
        
        async with self.session.post(f"{self.base_url}/responses/{response_id}/annotations", json=payload) as response:
            response.raise_for_status()
            return await response.json()
    
    async def list_responses(self) -> list:
        """List all responses"""
        async with self.session.get(f"{self.base_url}/responses") as response:
            response.raise_for_status()
            return await response.json()


async def example_basic_usage():
    """Example: Basic response creation and retrieval"""
    print("=== Example 1: Basic Usage ===")
    
    async with StreamingAnnotationsClient() as client:
        # Create a simple response
        response = await client.create_response(
            model="gpt-4o",
            input_text="Generate a data analysis report with charts",
            stream=False
        )
        
        print(f"Created response: {response['id']}")
        print(f"Status: {response['status']}")
        print(f"Model: {response['model']}")
        
        if response['placeholder_links']:
            print(f"Detected {len(response['placeholder_links'])} placeholder links:")
            for link in response['placeholder_links']:
                print(f"  - {link['filename']} at position {link['position']}")
        
        print(f"Output: {response['output'][0]['content'][0]['text']}")
        print()


async def example_streaming():
    """Example: Streaming response with real-time updates"""
    print("=== Example 2: Streaming Response ===")
    
    async with StreamingAnnotationsClient() as client:
        # Create streaming response
        response = await client.create_response(
            model="gpt-4o",
            input_text="Create multiple analysis files with detailed reports",
            stream=True
        )
        
        print(f"Streaming response: {response['id']}")
        
        # Stream the events
        full_text = ""
        async for event in client.stream_response(response['id']):
            if event['type'] == 'response.start':
                print("🚀 Stream started")
            
            elif event['type'] == 'response.output_text.delta':
                delta = event.get('delta', '')
                full_text += delta
                print(f"📝 Text chunk: '{delta}'", end='', flush=True)
            
            elif event['type'] == 'response.output_text.done':
                print(f"\n✅ Text complete: {len(full_text)} characters")
            
            elif event['type'] == 'response.annotation':
                annotation = event['annotation']
                print(f"📎 Annotation: {annotation['filename']} -> {annotation['download_url']}")
            
            elif event['type'] == 'response.done':
                print("🏁 Stream finished")
                break
        
        print()


async def example_annotation_workflow():
    """Example: Complete annotation workflow"""
    print("=== Example 3: Annotation Workflow ===")
    
    async with StreamingAnnotationsClient() as client:
        # Create response with known placeholder
        response = await client.create_response(
            model="gpt-4o",
            input_text="I'll create a sales analysis report for you: [Sales Report](sandbox:/mnt/data/sales_analysis.csv)",
            stream=False
        )
        
        response_id = response['id']
        print(f"Created response with placeholders: {response_id}")
        
        # Show original content with placeholder
        original_text = response['output'][0]['content'][0]['text']
        print(f"Original text: {original_text}")
        
        # Simulate annotation arrival (would come from actual file processing)
        print("\n⏳ Simulating file processing...")
        await asyncio.sleep(1)
        
        # Add annotation
        annotation = await client.add_annotation(
            response_id=response_id,
            container_id="sales_container_123",
            file_id="sales_file_456",
            filename="sales_analysis.csv"
        )
        
        print(f"📎 Added annotation: {annotation['id']}")
        print(f"   Container: {annotation['container_id']}")
        print(f"   File ID: {annotation['file_id']}")
        print(f"   Download URL: {annotation['download_url']}")
        
        # Get updated response to see rewritten content
        updated_response = await client.get_response(response_id)
        updated_text = updated_response['output'][0]['content'][0]['text']
        
        print(f"\nUpdated text: {updated_text}")
        print("✅ Placeholder link successfully rewritten!")
        
        print()


async def example_background_processing():
    """Example: Background processing with status polling"""
    print("=== Example 4: Background Processing ===")
    
    async with StreamingAnnotationsClient() as client:
        # Create background response
        response = await client.create_response(
            model="gpt-4o",
            input_text="Perform complex data analysis with multiple output files",
            background=True
        )
        
        response_id = response['id']
        print(f"Started background task: {response_id}")
        print(f"Initial status: {response['status']}")
        
        # Poll for completion
        while True:
            current_response = await client.get_response(response_id)
            status = current_response['status']
            print(f"Status: {status}")
            
            if status == 'completed':
                print("✅ Background processing completed!")
                output_text = current_response['output'][0]['content'][0]['text']
                print(f"Result: {output_text}")
                break
            elif status == 'failed':
                print("❌ Background processing failed!")
                break
            elif status in ['queued', 'in_progress']:
                print("⏳ Still processing...")
                await asyncio.sleep(1)
            else:
                break
        
        print()


async def example_list_and_manage():
    """Example: List and manage responses"""
    print("=== Example 5: Response Management ===")
    
    async with StreamingAnnotationsClient() as client:
        # Create a few responses
        response_ids = []
        for i in range(3):
            response = await client.create_response(
                model="gpt-4o",
                input_text=f"Test response {i+1}",
                stream=False
            )
            response_ids.append(response['id'])
        
        print(f"Created {len(response_ids)} responses")
        
        # List all responses
        all_responses = await client.list_responses()
        print(f"Total responses in system: {len(all_responses)}")
        
        for resp in all_responses[:5]:  # Show first 5
            print(f"  - {resp['id']}: {resp['status']} ({resp['model']})")
        
        print()


async def main():
    """Run all examples"""
    examples = [
        example_basic_usage,
        example_streaming,
        example_annotation_workflow,
        example_background_processing,
        example_list_and_manage
    ]
    
    print("🚀 Streaming Annotations API - Client Examples\n")
    print("Make sure the API server is running on http://localhost:8000\n")
    
    for example in examples:
        try:
            await example()
        except aiohttp.ClientError as e:
            print(f"❌ Connection error in {example.__name__}: {e}")
            print("   Make sure the API server is running!\n")
        except Exception as e:
            print(f"❌ Error in {example.__name__}: {e}\n")
    
    print("✅ All examples completed!")


if __name__ == "__main__":
    asyncio.run(main())
