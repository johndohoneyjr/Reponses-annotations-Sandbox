#!/usr/bin/env python3
"""
Server startup script for Streaming Annotations API
"""

import uvicorn
import os

if __name__ == "__main__":
    # Set the Python path
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,  # Use standard port 8000
        reload=True,
        log_level="info",
        access_log=True
    )
