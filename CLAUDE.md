# Neura AI Platform

## Stack
- **Desktop App**: PySide6 (Python GUI) / Dynamic Island HUD
- **Terminal Brain**: Python Async NEURA Brain (`neura.py`)
- **Web App**: Next.js 14 (TypeScript) with Tailwind CSS
- **AI Model**: Google Gemini API via `google-genai` / `neura.py`
- **Voice**: faster-whisper (local) + edge-tts + QMediaPlayer
- **Security Engine**: `security/` policy enforcement, audit logging, guarded tool execution
- **Backend**: FastAPI async REST API with SSE streaming
- **Database**: PostgreSQL with pgvector extension for RAG
- **Cache**: Redis for caching and session management

## Commands
- Run Desktop App: `python neura_app.py`
- Run Terminal Brain: `python neura.py`
- Run Web App: `cd apps/web && npm run dev`
- Run API Server: `cd apps/api && uvicorn main:app --reload`
- Run Tests: `python -m pytest tests -v`
- Full Stack: `docker-compose up --build`
- Install dependencies: `python -m pip install -r requirements_full.txt`

## Architecture & Conventions
- **FastAPI Backend**: Async REST API with SSE streaming for real-time responses
- **Next.js Frontend**: Server Components with React Query for state management
- **Cross-thread Signals**: Use explicit `Qt.ConnectionType.QueuedConnection` for GUI updates
- **SSL Fallback**: `httpx.Client(verify=False)` for corporate networks / Windows certificate issues
- **32+ Tools**: Registered in NEURA brain for system control, file ops, screen perception, search
- **32+ Tools**: Registered in NEURA brain for system control, file ops, screen perception, search
- **API Routes**: `/api/v1/chat/stream` - SSE streaming endpoint
- **Web Pages**: `/app/chat`, `/app/agents`, `/app/files`, `/app/knowledge`, `/app/security`

## Streaming Engine (v4.5)
- **True async token streaming** via Google Gemini's `:streamingGenerateContent` endpoint
- **Connection pooling** with httpx.AsyncClient (10 keepalive, 20 max connections)
- **Stream cancellation** via `StreamCancelToken` for voice interruption
- **SSE JSON parsing** with proper text extraction from `candidates[].content.parts[].text`
- **Tool call detection** in streaming responses
- **SSL fallback** to `verify=False` for corporate networks

## Web Application Structure
- **Frontend**: `apps/web/` - Next.js 14 app directory structure
- **API Routes**: `apps/web/pages/api/v1/` - Proxy endpoints for backend
- **UI Components**: `apps/web/components/ui/` - Reusable components with shadcn/ui style
- **Hooks**: `apps/web/hooks/` - Custom React hooks for data fetching
- **Types**: `apps/web/types/` - TypeScript type definitions
- **Utils**: `apps/web/lib/utils.ts` - Common utilities
- **Styles**: `apps/web/app/globals.css` - Tailwind CSS base styles

## API Endpoints
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/chat/stream` | POST | SSE streaming chat |
| `/api/v1/agents` | GET/POST | Agent management |
| `/api/v1/agents/{id}` | GET/PATCH/DELETE | Single agent ops |
| `/api/v1/files` | GET/POST | File management |
| `/api/v1/knowledge/collections` | GET/POST | RAG collections |
| `/api/v1/security/audit` | GET | Audit logs |
| `/api/v1/security/policies` | GET/POST | Security policies |
