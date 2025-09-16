#!/usr/bin/env python3
"""
Swagger Documentation Demo
=========================

This script demonstrates how to interact with the enhanced Swagger UI
for the Streaming Annotations API.

Run this to test the API endpoints using the comprehensive documentation.
"""

import webbrowser
import time
import subprocess
import sys
from pathlib import Path


def main():
    """Launch the API server and open Swagger documentation"""
    
    print("🚀 Starting Enhanced Streaming Annotations API Demo")
    print("=" * 60)
    
    # Path setup
    project_root = Path(__file__).parent
    venv_python = project_root / "venv" / "bin" / "python"
    
    if not venv_python.exists():
        print("❌ Virtual environment not found. Please run setup first:")
        print("   python -m venv venv")
        print("   source venv/bin/activate")  
        print("   pip install -r requirements.txt")
        sys.exit(1)
    
    print("📚 Enhanced Swagger Documentation Features:")
    print("  ✓ Interactive API testing interface")
    print("  ✓ Detailed endpoint documentation with examples")
    print("  ✓ Real-time request/response validation")
    print("  ✓ Organized endpoint groupings")
    print("  ✓ Parameter validation with constraints")
    print("  ✓ Complete OpenAI Responses API compatibility")
    print()
    
    print("🌐 Documentation URLs:")
    print("  • Primary Swagger UI: http://localhost:8000/docs")
    print("  • Alternative ReDoc:  http://localhost:8000/redoc") 
    print("  • OpenAPI Schema:     http://localhost:8000/openapi.json")
    print()
    
    print("🧪 Test Examples Available:")
    print("  • Response Creation with placeholder links")
    print("  • Real-time streaming with Server-Sent Events")
    print("  • File annotation management") 
    print("  • Download URL generation")
    print("  • Background task processing")
    print()
    
    print("🎯 Key Testing Scenarios:")
    print('  1. Create response with: [Report](sandbox:/mnt/data/sales_report.csv)')
    print("  2. Stream real-time responses via SSE")
    print("  3. Add file annotations dynamically")
    print("  4. Generate secure download URLs")
    print("  5. Monitor response lifecycle")
    print()
    
    try:
        print("🔧 Starting FastAPI server...")
        # Start server in background
        server_cmd = [
            str(venv_python), "-m", "uvicorn", 
            "app.main:app", "--reload", "--port", "8000"
        ]
        
        server_process = subprocess.Popen(
            server_cmd, 
            cwd=project_root,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )
        
        print("⏱️  Waiting for server to start...")
        time.sleep(3)
        
        if server_process.poll() is None:
            print("✅ Server started successfully!")
            print()
            print("🌟 Opening Enhanced Swagger Documentation...")
            
            # Open Swagger UI in default browser
            webbrowser.open("http://localhost:8000/docs")
            
            print()
            print("🎉 Demo Ready!")
            print("─" * 60)
            print("The enhanced Swagger UI is now open in your browser.")
            print("Try the interactive examples and explore the detailed documentation!")
            print()
            print("Press Ctrl+C to stop the server when done.")
            
            # Keep server running
            try:
                server_process.wait()
            except KeyboardInterrupt:
                print("\n⏹️  Shutting down server...")
                server_process.terminate()
                server_process.wait()
                print("✅ Server stopped successfully!")
                
        else:
            print("❌ Failed to start server")
            if server_process.stdout:
                print("Server output:", server_process.stdout.read())
            
    except Exception as e:
        print(f"❌ Error running demo: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
