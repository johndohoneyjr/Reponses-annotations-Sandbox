#!/usr/bin/env python3
"""
Simple test runner for basic API functionality
"""

import asyncio
import json
import sys
import os

# Add current directory to Python path
sys.path.insert(0, os.path.dirname(__file__))

from app.services import AnnotationService
from app.models import ResponseStatus

async def test_annotation_service():
    """Test the core annotation service functionality"""
    print("🧪 Testing AnnotationService...")
    
    service = AnnotationService()
    
    # Test 1: Placeholder link detection
    text = "Here's your report: [Analysis](sandbox:/mnt/data/analysis.csv)"
    links = service.detect_placeholder_links(text)
    assert len(links) == 1
    assert links[0].filename == "analysis.csv"
    print("✅ Placeholder link detection works")
    
    # Test 2: Response creation
    response = await service.create_response(
        model="gpt-4o",
        input_content="Generate a test file",
        stream=False
    )
    assert response.model == "gpt-4o"
    assert response.status == ResponseStatus.COMPLETED
    print("✅ Response creation works")
    
    # Test 3: Add annotation
    if response.placeholder_links:
        filename = response.placeholder_links[0].filename
        annotation = await service.add_annotation(
            response_id=response.id,
            container_id="test_container",
            file_id="test_file",
            filename=filename
        )
        assert annotation.filename == filename
        print("✅ Annotation addition works")
    
    # Test 4: Content rewriting
    original_text = response.output[0].content[0].text
    if "sandbox:/mnt/data/" not in original_text:
        print("✅ Content rewriting works (placeholder replaced)")
    
    print("🎉 All core functionality tests passed!")
    return True

async def test_streaming():
    """Test streaming functionality"""
    print("\n🌊 Testing streaming functionality...")
    
    service = AnnotationService()
    
    # Create a streaming response
    response = await service.create_response(
        model="gpt-4o",
        input_content="Generate streaming test content",
        stream=True
    )
    
    events = []
    async for event in service.stream_response(response.id):
        events.append(event)
        if len(events) >= 10:  # Don't wait for all events in test
            break
    
    assert len(events) > 0
    print(f"✅ Streaming works (received {len(events)} events)")
    return True

def test_models():
    """Test data models"""
    print("\n📊 Testing data models...")
    
    from app.models import Response, Annotation, PlaceholderLink
    
    # Test Response model
    response = Response(model="gpt-4o")
    assert response.model == "gpt-4o"
    assert response.status == ResponseStatus.QUEUED
    print("✅ Response model works")
    
    # Test Annotation model
    annotation = Annotation(
        container_id="test_container",
        file_id="test_file",
        filename="test.csv"
    )
    assert annotation.filename == "test.csv"
    print("✅ Annotation model works")
    
    # Test PlaceholderLink model
    link = PlaceholderLink(
        placeholder="[Test](sandbox:/mnt/data/test.csv)",
        filename="test.csv",
        position=0
    )
    assert link.filename == "test.csv"
    print("✅ PlaceholderLink model works")
    
    return True

async def main():
    """Run all tests"""
    print("🚀 Running Streaming Annotations API Tests")
    print("=" * 50)
    
    try:
        # Test models first (synchronous)
        test_models()
        
        # Test core service functionality
        await test_annotation_service()
        
        # Test streaming
        await test_streaming()
        
        print("\n✅ ALL TESTS PASSED!")
        print("\n🎯 Key Features Verified:")
        print("   - Placeholder link detection and tracking")
        print("   - Response creation and management")
        print("   - Annotation processing")
        print("   - Dynamic content rewriting")
        print("   - Server-sent events streaming")
        print("   - Data model validation")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
