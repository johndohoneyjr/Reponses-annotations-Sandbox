"""
Configuration module for Streaming Annotations API

This module handles environment variables and application settings.
"""

import os
from typing import Optional
from pydantic import BaseSettings


class Settings(BaseSettings):
    """Application settings with environment variable support"""
    
    # Server Configuration
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "info"
    reload: bool = True
    
    # API Configuration
    title: str = "Streaming Annotations API"
    description: str = "FastAPI implementation for streaming annotations following OpenAI Responses API patterns"
    version: str = "1.0.0"
    
    # File Storage Configuration
    base_download_url: str = "https://api.example.com"
    storage_backend: str = "memory"  # memory, s3, azure, gcs
    
    # Performance Configuration
    max_responses: int = 1000
    cleanup_interval: int = 3600  # seconds
    max_connections: int = 100
    connection_timeout: int = 30
    
    # Security Configuration
    cors_origins: list = ["*"]  # Configure for production
    api_key: Optional[str] = None
    
    # Background Task Configuration
    max_background_tasks: int = 50
    background_task_timeout: int = 3600  # seconds
    
    # Streaming Configuration
    chunk_size: int = 10
    stream_delay: float = 0.05  # seconds between chunks
    
    # Annotation Configuration
    max_annotations_per_response: int = 100
    annotation_timeout: int = 300  # seconds
    
    # Database Configuration (for future use)
    database_url: Optional[str] = None
    redis_url: Optional[str] = None
    
    class Config:
        env_file = ".env"
        env_prefix = "API_"
        case_sensitive = False


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get application settings"""
    return settings
