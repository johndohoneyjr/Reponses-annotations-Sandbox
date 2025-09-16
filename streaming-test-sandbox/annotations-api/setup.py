#!/usr/bin/env python3
"""
Setup script for Streaming Annotations API

This script helps set up the development environment and run tests.
"""

import subprocess
import sys
import os
from pathlib import Path


def run_command(command, description):
    """Run a shell command with error handling"""
    print(f"\n🔧 {description}")
    print(f"Running: {command}")
    
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error: {e}")
        if e.stderr:
            print(f"Error output: {e.stderr}")
        return False


def check_python_version():
    """Check if Python version is compatible"""
    print("🐍 Checking Python version...")
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print(f"❌ Python {version.major}.{version.minor} is not supported. Please use Python 3.8+")
        return False
    
    print(f"✅ Python {version.major}.{version.minor}.{version.micro} is compatible")
    return True


def install_dependencies():
    """Install required dependencies"""
    print("\n📦 Installing dependencies...")
    
    # Check if requirements.txt exists
    if not Path("requirements.txt").exists():
        print("❌ requirements.txt not found")
        return False
    
    return run_command("pip install -r requirements.txt", "Installing Python packages")


def run_tests():
    """Run the test suite"""
    print("\n🧪 Running tests...")
    
    # Install test dependencies if not already installed
    run_command("pip install pytest pytest-asyncio httpx", "Installing test dependencies")
    
    # Run tests
    return run_command("pytest tests/ -v", "Running test suite")


def start_server():
    """Start the development server"""
    print("\n🚀 Starting development server...")
    print("Server will be available at: http://localhost:8000")
    print("API Documentation: http://localhost:8000/docs")
    print("Press Ctrl+C to stop the server")
    
    try:
        subprocess.run(["python", "server.py"], check=True)
    except KeyboardInterrupt:
        print("\n👋 Server stopped")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to start server: {e}")


def show_project_structure():
    """Show project structure"""
    print("\n📁 Project Structure:")
    print("""
streaming-test-sandbox/annotations-api/
├── app/
│   ├── __init__.py          # Package initialization
│   ├── main.py              # FastAPI application & endpoints
│   ├── models.py            # Pydantic data models
│   └── services.py          # Core business logic
├── tests/
│   ├── __init__.py          # Test package
│   └── test_api.py          # Comprehensive test suite
├── examples/
│   ├── client_example.py    # Python client example
│   └── web_demo.html        # HTML/JavaScript demo
├── requirements.txt         # Python dependencies
├── server.py               # Server startup script
├── setup.py               # This setup script
└── README.md              # Documentation
    """)


def show_usage_examples():
    """Show usage examples"""
    print("\n💡 Usage Examples:")
    print("""
1. Start the API server:
   python server.py

2. Run tests:
   pytest tests/ -v

3. Try the Python client example:
   python examples/client_example.py

4. Open the web demo:
   Open examples/web_demo.html in your browser

5. Manual API testing:
   curl -X POST http://localhost:8000/responses \\
        -H "Content-Type: application/json" \\
        -d '{"model": "gpt-4o", "input": "Generate a test report"}'
    """)


def main():
    """Main setup function"""
    print("🌊 Streaming Annotations API - Setup Script")
    print("=" * 50)
    
    # Change to script directory
    script_dir = Path(__file__).parent
    os.chdir(script_dir)
    
    # Check Python version
    if not check_python_version():
        return False
    
    # Show project structure
    show_project_structure()
    
    # Install dependencies
    if not install_dependencies():
        print("❌ Failed to install dependencies")
        return False
    
    print("\n✅ Setup completed successfully!")
    
    # Ask user what to do next
    print("\n🤔 What would you like to do next?")
    print("1. Run tests")
    print("2. Start development server")
    print("3. Show usage examples")
    print("4. Exit")
    
    while True:
        choice = input("\nEnter your choice (1-4): ").strip()
        
        if choice == "1":
            run_tests()
            break
        elif choice == "2":
            start_server()
            break
        elif choice == "3":
            show_usage_examples()
            break
        elif choice == "4":
            print("👋 Goodbye!")
            break
        else:
            print("❌ Invalid choice. Please enter 1-4.")
    
    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
