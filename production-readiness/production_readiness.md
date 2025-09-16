# Production Readiness Checklist
## From Prototype to Production-Ready Streaming Annotations API

This document provides a comprehensive checklist for transforming the current prototype implementation into a production-ready system. Each item includes explanations, code samples, and implementation guidance.

---

## 🎯 **Service Architecture Migration**

### ✅ **Current State: Mock AnnotationService**
The current `AnnotationService` in `/app/services.py` is a prototype with:
- In-memory storage: `self.responses: Dict[str, Response] = {}`
- Simulated file operations and mock container/file management
- Fake streaming with generated text chunks for demonstration
- Mock URLs as placeholder download URLs

### 🔄 **Production Implementation: Service Abstraction Layer**

The architecture already supports easy service replacement via dependency injection:

```python
# Current mock initialization (main.py line 149)
@asynccontextmanager
async def lifespan(app: FastAPI):
    global annotation_service
    annotation_service = AnnotationService()  # Mock version
```

**✅ TODO: Replace with production service**
```python
# Production service initialization
@asynccontextmanager
async def lifespan(app: FastAPI):
    global annotation_service
    
    # Option 1: Azure-based service
    annotation_service = AzureAnnotationService(
        storage_account=os.getenv("AZURE_STORAGE_ACCOUNT_NAME"),
        cosmos_connection=os.getenv("AZURE_COSMOS_CONNECTION"),
        openai_api_key=os.getenv("OPENAI_API_KEY")
    )
    
    # Option 2: Database-backed service  
    # annotation_service = DatabaseAnnotationService(
    #     db_session=get_db_session(),
    #     file_storage=get_storage_client()
    # )
    
    # Option 3: Microservices integration
    # annotation_service = MicroserviceAnnotationService(
    #     ai_service_url=os.getenv("AI_SERVICE_URL"),
    #     storage_service_url=os.getenv("STORAGE_SERVICE_URL")
    # )
```

---

## 🗄️ **Data Persistence Layer**

### ✅ **Current State: In-Memory Storage**
```python
# Current mock storage in services.py
class AnnotationService:
    def __init__(self):
        self.responses: Dict[str, Response] = {}  # Lost on restart
        self.background_tasks: Dict[str, asyncio.Task] = {}
```

### 🔄 **Production Implementation Options**

#### **Option A: Azure Cosmos DB + Azure Blob Storage**
```python
# File: app/services/azure_annotation_service.py
from azure.cosmos import CosmosClient
from azure.storage.blob import BlobServiceClient
from azure.identity import DefaultAzureCredential

class AzureAnnotationService(AnnotationService):
    def __init__(self, cosmos_connection: str, storage_account: str):
        # Cosmos DB for response metadata
        self.cosmos_client = CosmosClient.from_connection_string(cosmos_connection)
        self.database = self.cosmos_client.get_database_client("annotations_db")
        self.container = self.database.get_container_client("responses")
        
        # Blob Storage for file content
        credential = DefaultAzureCredential()
        self.blob_client = BlobServiceClient(
            account_url=f"https://{storage_account}.blob.core.windows.net",
            credential=credential
        )
    
    async def create_response(self, model: str, input_content: str, **kwargs) -> Response:
        response = Response(
            model=model,
            input=[Message(role=MessageRole.USER, content=[Content(type=ContentType.TEXT, text=input_content)])]
        )
        
        # Store in Cosmos DB
        await self.container.upsert_item(response.dict())
        
        # Real OpenAI API call (if needed)
        if not kwargs.get('mock', False):
            # Implement real AI service integration
            pass
            
        return response
    
    def get_response(self, response_id: str) -> Optional[Response]:
        try:
            item = self.container.read_item(item=response_id, partition_key=response_id)
            return Response(**item)
        except Exception:
            return None
```

**✅ TODO Items:**
- [ ] Set up Azure Cosmos DB account and database
- [ ] Configure Azure Blob Storage containers
- [ ] Implement Azure authentication (Managed Identity recommended)
- [ ] Add connection string management via Azure Key Vault
- [ ] Create database schema and indexing strategy

#### **Option B: PostgreSQL + File Storage**
```python
# File: app/services/database_annotation_service.py
import asyncpg
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

class DatabaseAnnotationService(AnnotationService):
    def __init__(self, database_url: str, storage_client):
        self.engine = create_async_engine(database_url)
        self.storage = storage_client
    
    async def create_response(self, model: str, input_content: str, **kwargs) -> Response:
        async with AsyncSession(self.engine) as session:
            # Store response in PostgreSQL
            db_response = ResponseModel(
                id=response.id,
                model=model,
                input_content=input_content,
                status=ResponseStatus.QUEUED,
                created_at=datetime.utcnow()
            )
            session.add(db_response)
            await session.commit()
            
            return response
```

**✅ TODO Items:**
- [ ] Design database schema for responses, annotations, and files
- [ ] Set up PostgreSQL/SQL Server instance
- [ ] Implement database migrations with Alembic
- [ ] Add connection pooling and retry logic
- [ ] Configure backup and disaster recovery

---

## 📁 **File Storage Integration**

### ✅ **Current State: Mock File Operations**
```python
# Current mock file handling
def generate_download_url(self, container_id: str, file_id: str, filename: str) -> str:
    return f"https://api.example.com/containers/{container_id}/files/{file_id}/content"
```

### 🔄 **Production Implementation: Azure Blob Storage**

```python
# File: app/services/azure_storage_service.py
from azure.storage.blob import BlobServiceClient, generate_blob_sas, BlobSasPermissions
from datetime import datetime, timedelta

class AzureBlobStorageService:
    def __init__(self, account_name: str, account_key: str):
        self.account_name = account_name
        self.account_key = account_key
        self.blob_service_client = BlobServiceClient(
            account_url=f"https://{account_name}.blob.core.windows.net",
            credential=account_key
        )
    
    async def upload_file(self, container_name: str, blob_name: str, 
                         file_content: bytes, metadata: dict = None) -> str:
        """Upload file to Azure Blob Storage"""
        blob_client = self.blob_service_client.get_blob_client(
            container=container_name, 
            blob=blob_name
        )
        
        await blob_client.upload_blob(
            file_content, 
            overwrite=True,
            metadata=metadata or {}
        )
        
        return blob_client.url
    
    def generate_download_url(self, container_name: str, blob_name: str, 
                            expiry_hours: int = 24) -> str:
        """Generate secure SAS URL for file download"""
        sas_token = generate_blob_sas(
            account_name=self.account_name,
            container_name=container_name,
            blob_name=blob_name,
            account_key=self.account_key,
            permission=BlobSasPermissions(read=True),
            expiry=datetime.utcnow() + timedelta(hours=expiry_hours)
        )
        
        return f"https://{self.account_name}.blob.core.windows.net/{container_name}/{blob_name}?{sas_token}"
    
    async def get_file_metadata(self, container_name: str, blob_name: str) -> dict:
        """Get file metadata including size, content type, etc."""
        blob_client = self.blob_service_client.get_blob_client(
            container=container_name,
            blob=blob_name
        )
        
        properties = await blob_client.get_blob_properties()
        return {
            "size": properties.size,
            "content_type": properties.content_settings.content_type,
            "last_modified": properties.last_modified,
            "metadata": properties.metadata
        }
```

**✅ TODO Items:**
- [ ] Set up Azure Storage Account with appropriate performance tier
- [ ] Create blob containers with proper access levels
- [ ] Implement file upload endpoint with multipart support
- [ ] Add file validation (size limits, type checking, virus scanning)
- [ ] Configure CDN for global file distribution
- [ ] Implement file retention and cleanup policies

---

## 🤖 **AI Service Integration**

### ✅ **Current State: Mock AI Responses**
```python
# Current mock streaming in services.py
async def stream_response(self, response_id: str) -> AsyncGenerator[StreamingEvent, None]:
    # Simulate streaming with fake text chunks
    mock_chunks = ["Hello", " there", "! How", " can", " I", " help", " you", " today", "?"]
```

### 🔄 **Production Implementation: Real OpenAI Integration**

```python
# File: app/services/openai_service.py
import openai
from openai import AsyncOpenAI

class OpenAIService:
    def __init__(self, api_key: str, base_url: str = None):
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url  # For Azure OpenAI: https://your-resource.openai.azure.com
        )
    
    async def stream_completion(self, model: str, messages: List[dict], 
                               temperature: float = 1.0, max_tokens: int = None):
        """Stream real AI completion"""
        try:
            stream = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content is not None:
                    yield StreamingEvent(
                        type=EventType.RESPONSE_OUTPUT_TEXT_DELTA,
                        delta=chunk.choices[0].delta.content,
                        response_id=response_id,
                        sequence_number=self.sequence_counter
                    )
                    self.sequence_counter += 1
                    
        except Exception as e:
            yield StreamingEvent(
                type=EventType.ERROR,
                error=str(e),
                response_id=response_id
            )
```

**✅ TODO Items:**
- [ ] Set up OpenAI API account or Azure OpenAI Service
- [ ] Implement proper API key management (Azure Key Vault)
- [ ] Add rate limiting and error handling for API calls
- [ ] Implement token usage tracking and cost monitoring
- [ ] Add support for different AI models and providers
- [ ] Configure request/response logging for debugging

---

## 🔒 **Authentication & Authorization**

### ✅ **Current State: No Authentication**
```python
# Current CORS allows all origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Security risk in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 🔄 **Production Implementation: JWT + Azure AD**

```python
# File: app/auth/jwt_auth.py
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from jwt import PyJWTError

security = HTTPBearer()

class AuthService:
    def __init__(self, jwt_secret: str, jwt_algorithm: str = "HS256"):
        self.secret = jwt_secret
        self.algorithm = jwt_algorithm
    
    def verify_token(self, credentials: HTTPAuthorizationCredentials = Depends(security)):
        try:
            payload = jwt.decode(
                credentials.credentials, 
                self.secret, 
                algorithms=[self.algorithm]
            )
            user_id = payload.get("sub")
            if user_id is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid authentication credentials"
                )
            return user_id
        except PyJWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials"
            )

# Update endpoints to require authentication
@app.post("/responses", dependencies=[Depends(auth_service.verify_token)])
async def create_response(request: CreateResponseRequest, ...):
    # Now requires valid JWT token
```

**✅ TODO Items:**
- [ ] Choose authentication strategy (JWT, OAuth 2.0, Azure AD)
- [ ] Implement user registration and login endpoints
- [ ] Add role-based access control (RBAC)
- [ ] Configure API key authentication for service-to-service calls
- [ ] Implement rate limiting per user/API key
- [ ] Set up proper CORS configuration for production domains

---

## 📊 **Monitoring & Observability**

### ✅ **Current State: Basic Logging**
```python
# Current basic logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
```

### 🔄 **Production Implementation: Application Insights + Structured Logging**

```python
# File: app/monitoring/telemetry.py
from azure.monitor.opentelemetry import configure_azure_monitor
from opentelemetry import trace, metrics
import structlog

# Configure Azure Application Insights
configure_azure_monitor(
    connection_string=os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
)

# Structured logging setup
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

# Custom middleware for request tracking
@app.middleware("http")
async def request_tracking_middleware(request: Request, call_next):
    start_time = time.time()
    
    response = await call_next(request)
    
    process_time = time.time() - start_time
    logger.info(
        "request_processed",
        method=request.method,
        url=str(request.url),
        status_code=response.status_code,
        process_time=process_time
    )
    
    return response
```

**✅ TODO Items:**
- [ ] Set up Azure Application Insights or equivalent monitoring
- [ ] Implement distributed tracing across services
- [ ] Add custom metrics for business logic (response creation rate, streaming duration, etc.)
- [ ] Configure alerting for error rates and performance degradation
- [ ] Set up health check endpoints for load balancers
- [ ] Implement log aggregation and search capabilities

---

## 🚀 **Performance & Scalability**

### ✅ **Current State: Single Instance**
```python
# Current development server configuration
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
```

### 🔄 **Production Implementation: Containerized + Auto-scaling**

```dockerfile
# File: Dockerfile
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/
COPY server.py .

# Create non-root user
RUN adduser --disabled-password --gecos '' appuser && chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Production server configuration
EXPOSE 8000
CMD ["gunicorn", "app.main:app", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "-b", "0.0.0.0:8000"]
```

```yaml
# File: docker-compose.prod.yml
version: '3.8'
services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - AZURE_STORAGE_ACCOUNT_NAME=${AZURE_STORAGE_ACCOUNT_NAME}
      - AZURE_COSMOS_CONNECTION=${AZURE_COSMOS_CONNECTION}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - APPLICATIONINSIGHTS_CONNECTION_STRING=${APPLICATIONINSIGHTS_CONNECTION_STRING}
    deploy:
      replicas: 3
      resources:
        limits:
          cpus: '0.5'
          memory: 512M
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```

**✅ TODO Items:**
- [ ] Containerize the application with Docker
- [ ] Set up container orchestration (Kubernetes, Docker Swarm, or Azure Container Apps)
- [ ] Implement horizontal pod autoscaling based on CPU/memory/custom metrics
- [ ] Configure load balancing with session affinity for streaming connections
- [ ] Set up Redis for session storage and caching
- [ ] Implement database connection pooling and read replicas
- [ ] Configure CDN for static assets and file downloads

---

## 🔐 **Security Hardening**

### ✅ **Current State: Development Security**
- No input validation beyond Pydantic models
- Basic CORS configuration
- No security headers

### 🔄 **Production Implementation: Comprehensive Security**

```python
# File: app/security/middleware.py
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
import secrets

# Add security middleware
app.add_middleware(
    TrustedHostMiddleware, 
    allowed_hosts=["yourdomain.com", "*.yourdomain.com"]
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

# Security headers middleware
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    
    return response

# Input validation and sanitization
from pydantic import validator
import bleach

class SecureCreateResponseRequest(CreateResponseRequest):
    @validator('input', pre=True)
    def sanitize_input(cls, v):
        if isinstance(v, str):
            return bleach.clean(v, tags=[], attributes={}, strip=True)
        return v
```

**✅ TODO Items:**
- [ ] Implement comprehensive input validation and sanitization
- [ ] Add request size limits to prevent DoS attacks
- [ ] Set up Web Application Firewall (WAF)
- [ ] Configure SSL/TLS certificates and HTTPS redirect
- [ ] Implement API rate limiting with sliding window
- [ ] Add vulnerability scanning to CI/CD pipeline
- [ ] Set up secrets management (Azure Key Vault, HashiCorp Vault)
- [ ] Implement audit logging for security events

---

## 🧪 **Testing Strategy**

### ✅ **Current State: Basic Testing**
```python
# Current test structure in tests/test_api.py
# Basic unit and integration tests
```

### 🔄 **Production Implementation: Comprehensive Test Suite**

```python
# File: tests/test_performance.py
import pytest
import asyncio
from httpx import AsyncClient
import time

@pytest.mark.asyncio
async def test_streaming_performance():
    """Test streaming response performance under load"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        start_time = time.time()
        
        # Create response
        response = await client.post("/responses", json={
            "model": "gpt-4",
            "input": "Generate a long report with multiple sections",
            "stream": True
        })
        
        response_id = response.json()["id"]
        
        # Test streaming performance
        async with client.stream("GET", f"/responses/{response_id}/stream") as stream:
            chunks = []
            async for chunk in stream.aiter_text():
                chunks.append(chunk)
                if len(chunks) >= 10:  # Test first 10 chunks
                    break
        
        elapsed = time.time() - start_time
        assert elapsed < 5.0  # Should complete within 5 seconds
        assert len(chunks) >= 10

# File: tests/test_security.py
@pytest.mark.asyncio
async def test_sql_injection_protection():
    """Test protection against SQL injection"""
    malicious_input = "'; DROP TABLE responses; --"
    
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/responses", json={
            "model": "gpt-4",
            "input": malicious_input,
            "stream": False
        })
        
        # Should not cause server error
        assert response.status_code in [200, 400]  # Either success or validation error

# File: tests/test_load.py
import asyncio
import aiohttp
from concurrent.futures import ThreadPoolExecutor

async def test_concurrent_requests():
    """Test handling multiple concurrent requests"""
    async def make_request(session, i):
        async with session.post("http://localhost:8000/responses", json={
            "model": "gpt-4",
            "input": f"Test request {i}",
            "stream": False
        }) as response:
            return await response.json()
    
    async with aiohttp.ClientSession() as session:
        tasks = [make_request(session, i) for i in range(50)]
        results = await asyncio.gather(*tasks)
        
        # All requests should succeed
        assert len(results) == 50
        assert all("id" in result for result in results)
```

**✅ TODO Items:**
- [ ] Implement comprehensive unit tests with 90%+ coverage
- [ ] Add integration tests for all external dependencies
- [ ] Create performance/load tests for scalability validation
- [ ] Set up security testing (OWASP Top 10)
- [ ] Implement end-to-end tests with real file operations
- [ ] Add chaos engineering tests for resilience
- [ ] Configure automated testing in CI/CD pipeline
- [ ] Set up test data management and cleanup

---

## 📦 **CI/CD Pipeline**

### ✅ **Current State: Manual Deployment**
- No automated testing
- No deployment automation
- No environment management

### 🔄 **Production Implementation: Full DevOps Pipeline**

```yaml
# File: .github/workflows/ci-cd.yml
name: CI/CD Pipeline

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main ]

env:
  AZURE_WEBAPP_NAME: streaming-annotations-api
  AZURE_WEBAPP_PACKAGE_PATH: '.'
  PYTHON_VERSION: '3.11'

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_PASSWORD: postgres
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5

    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v3
      with:
        python-version: ${{ env.PYTHON_VERSION }}
    
    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
        pip install pytest pytest-asyncio pytest-cov
    
    - name: Run tests with coverage
      run: |
        pytest --cov=app --cov-report=xml --cov-report=html
    
    - name: Upload coverage to Codecov
      uses: codecov/codecov-action@v3
    
    - name: Security scan with Bandit
      run: |
        pip install bandit[toml]
        bandit -r app/ -f json -o bandit-report.json
    
    - name: Dependency security check
      run: |
        pip install safety
        safety check --json --output safety-report.json

  build:
    needs: test
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v3
    
    - name: Build Docker image
      run: |
        docker build -t ${{ env.AZURE_WEBAPP_NAME }}:${{ github.sha }} .
        docker tag ${{ env.AZURE_WEBAPP_NAME }}:${{ github.sha }} ${{ env.AZURE_WEBAPP_NAME }}:latest
    
    - name: Push to Azure Container Registry
      run: |
        echo ${{ secrets.ACR_PASSWORD }} | docker login ${{ secrets.ACR_REGISTRY }} -u ${{ secrets.ACR_USERNAME }} --password-stdin
        docker push ${{ secrets.ACR_REGISTRY }}/${{ env.AZURE_WEBAPP_NAME }}:${{ github.sha }}
        docker push ${{ secrets.ACR_REGISTRY }}/${{ env.AZURE_WEBAPP_NAME }}:latest

  deploy:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    environment: production
    
    steps:
    - name: Deploy to Azure Web App
      uses: azure/webapps-deploy@v2
      with:
        app-name: ${{ env.AZURE_WEBAPP_NAME }}
        publish-profile: ${{ secrets.AZURE_WEBAPP_PUBLISH_PROFILE }}
        images: '${{ secrets.ACR_REGISTRY }}/${{ env.AZURE_WEBAPP_NAME }}:${{ github.sha }}'
```

**✅ TODO Items:**
- [ ] Set up Git repository with proper branching strategy
- [ ] Configure automated testing on pull requests
- [ ] Set up Docker container registry (Azure ACR, Docker Hub)
- [ ] Implement infrastructure as code (Terraform, ARM templates)
- [ ] Configure automated deployment to staging and production
- [ ] Set up database migration automation
- [ ] Implement blue-green or canary deployment strategy
- [ ] Add deployment rollback capabilities

---

## 📋 **Environment Configuration**

### ✅ **Current State: Hardcoded Values**
```python
# Current hardcoded configuration
app = FastAPI(title="Streaming Annotations API", version="1.0.0")
```

### 🔄 **Production Implementation: Environment-Based Configuration**

```python
# File: app/config.py
from pydantic import BaseSettings, Field
from typing import Optional

class Settings(BaseSettings):
    # Application settings
    app_name: str = Field(default="Streaming Annotations API", env="APP_NAME")
    app_version: str = Field(default="1.0.0", env="APP_VERSION")
    debug: bool = Field(default=False, env="DEBUG")
    
    # Database settings
    database_url: str = Field(..., env="DATABASE_URL")
    database_pool_size: int = Field(default=20, env="DATABASE_POOL_SIZE")
    
    # Azure settings
    azure_storage_account: str = Field(..., env="AZURE_STORAGE_ACCOUNT_NAME")
    azure_storage_key: str = Field(..., env="AZURE_STORAGE_ACCOUNT_KEY")
    azure_cosmos_connection: str = Field(..., env="AZURE_COSMOS_CONNECTION")
    
    # OpenAI settings
    openai_api_key: str = Field(..., env="OPENAI_API_KEY")
    openai_base_url: Optional[str] = Field(None, env="OPENAI_BASE_URL")
    
    # Security settings
    jwt_secret: str = Field(..., env="JWT_SECRET")
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    
    # Performance settings
    max_concurrent_requests: int = Field(default=100, env="MAX_CONCURRENT_REQUESTS")
    request_timeout: int = Field(default=300, env="REQUEST_TIMEOUT")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()
```

**✅ TODO Items:**
- [ ] Create environment-specific configuration files
- [ ] Set up Azure Key Vault for sensitive configuration
- [ ] Implement configuration validation and defaults
- [ ] Add feature flags for gradual rollouts
- [ ] Configure logging levels per environment
- [ ] Set up configuration hot-reloading for non-sensitive settings

---

## 🎯 **Migration Strategy**

### **Phase 1: Foundation** (Week 1-2)
- [ ] Set up production database (Azure Cosmos DB or PostgreSQL)
- [ ] Implement basic authentication and authorization
- [ ] Add comprehensive logging and monitoring
- [ ] Create Docker containerization

### **Phase 2: Core Services** (Week 3-4)
- [ ] Replace mock AnnotationService with production implementation
- [ ] Integrate real AI service (OpenAI/Azure OpenAI)
- [ ] Implement Azure Blob Storage for file operations
- [ ] Add comprehensive error handling

### **Phase 3: Security & Performance** (Week 5-6)
- [ ] Implement security hardening measures
- [ ] Add rate limiting and input validation
- [ ] Set up performance monitoring and optimization
- [ ] Create comprehensive test suite

### **Phase 4: DevOps & Scaling** (Week 7-8)
- [ ] Set up CI/CD pipeline
- [ ] Configure auto-scaling and load balancing
- [ ] Implement disaster recovery procedures
- [ ] Conduct security audit and penetration testing

### **Phase 5: Go-Live** (Week 9-10)
- [ ] Deploy to staging environment
- [ ] Conduct end-to-end testing
- [ ] Train operations team
- [ ] Go-live with monitoring and support

---

## 📝 **Final Notes**

This checklist transforms the current prototype into a production-ready system following enterprise-grade practices. Each section can be implemented incrementally, allowing for gradual migration from prototype to production.

**Key Success Metrics:**
- ✅ 99.9% uptime SLA
- ✅ < 200ms response time for non-streaming endpoints
- ✅ Support for 1000+ concurrent streaming connections
- ✅ Zero security vulnerabilities
- ✅ Comprehensive monitoring and alerting
- ✅ Automated deployment and rollback capabilities

**Architecture Benefits:**
- 🔄 **Modular Design**: Easy to replace individual components
- 📈 **Scalable**: Horizontal and vertical scaling capabilities
- 🔒 **Secure**: Enterprise-grade security measures
- 🧪 **Testable**: Comprehensive testing at all levels
- 📊 **Observable**: Full visibility into system behavior
- 🚀 **Deployable**: Automated deployment pipeline
