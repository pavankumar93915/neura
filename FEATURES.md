# NEURA AI Platform Features

## Core Features

### 1. Dynamic Island HUD
- **Location**: `neura_app.py`, `dynamic_island.py`
- **Status**: ✅ Fully Integrated
- **Description**: macOS-style Dynamic Island bar with particle effects, voice activation, and real-time system status
- **Key Components**:
  - `HudBackground` - Custom widget with translucent background
  - Particle system for visual feedback
  - Voice activation button
  - System status indicators

### 2. Streaming Engine (v4.5)
- **Location**: `neura.py`, `apps/web/pages/api/v1/`
- **Status**: ✅ Production Ready
- **Description**: True async token streaming via Google Gemini's `:streamingGenerateContent` endpoint
- **Key Features**:
  - Connection pooling with httpx.AsyncClient (10 keepalive, 20 max connections)
  - SSE JSON parsing with proper text extraction
  - Stream cancellation via StreamCancelToken
  - SSL fallback for corporate networks

### 3. Security Engine
- **Location**: `security/`
- **Status**: ✅ Active
- **Description**: Policy enforcement, audit logging, and guarded tool execution
- **Components**:
  - `audit_logger.py` - Comprehensive audit trail
  - `policy_engine.py` - RBAC and tool allowlists
  - `guard.py` - Guarded tool execution

### 4. Knowledge Assistant (RAG)
- **Location**: `apps/web/app/knowledge/assistant/page.tsx`
- **Status**: ✅ Integrated
- **Description**: Semantic question answering over indexed documents
- **Pipeline**: Document → Embeddings → pgvector → Context Augmentation → Response

### 5. Performance Dashboard
- **Location**: `apps/web/app/performance/page.tsx`
- **Status**: ✅ Live
- **Description**: Real-time telemetry with TTFT, throughput, and latency metrics
- **Features**: WebSocket streaming, historical data, model comparison

### 6. Web Application
- **Location**: `apps/web/`
- **Status**: ✅ Operational
- **Pages**:
  - `/chat` - Conversational interface with SSE streaming
  - `/agents` - Agent lifecycle management
  - `/files` - Document library with drag-and-drop upload
  - `/knowledge` - Collection and vector configuration
  - `/security` - Audit log viewer

## Technology Stack

| Layer | Technology | Status |
|-------|------------|--------|
| Desktop GUI | PySide6 | ✅ Active |
| Backend API | FastAPI | ✅ Active |
| Frontend | Next.js 14 (TS) | ✅ Active |
| Database | PostgreSQL + pgvector | ✅ Active |
| Cache | Redis | ✅ Active |
| Voice | faster-whisper + edge-tts | ✅ Active |
| AI Model | Google Gemini API | ✅ Active |

## System Tools (32+)

Registered in NEURA brain for:
- System control (power, network, updates)
- File operations (read, write, move, delete)
- Screen perception (screenshots, OCR)
- Search capabilities (web, file, code)
- Process management (tasks, background jobs)

## Integration Points

1. **Desktop ↔ Web**: Shared session state via Redis
2. **Streaming Engine**: SSE endpoints for real-time updates
3. **Security Layer**: Middleware on all API routes
4. **Voice Pipeline**: faster-whisper → neura.py → Gemini streaming