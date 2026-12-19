# NEURA AI Platform — Code Walkthrough & Architecture Guide

Welcome to the comprehensive architecture walkthrough for the **NEURA AI Platform**. This guide explains the core systems, data flow, streaming pipeline, security mechanisms, and user interfaces in a clear, educational mentor style.

---

## 1. High-Level Architecture Overview

NEURA is designed around three primary layers working seamlessly together:

```
+-------------------------------------------------------------+
|                     Presentation Layer                      |
|  - PySide6 Desktop GUI (Dynamic Island HUD bar)             |
|  - Next.js 14 Web App (Full workspace, Chat, RAG, Agents)  |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                     Application / API Layer                 |
|  - FastAPI Async REST & SSE Streaming Engine (/api/v1)      |
|  - NEURABrain Core (neura.py)                               |
|  - Security Engine & Guarded Execution (security/)          |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                     Data & Service Layer                    |
|  - Google Gemini API (:streamingGenerateContent)           |
|  - PostgreSQL + pgvector (Semantic Search & RAG)            |
|  - Redis (Session state, real-time message cache)           |
|  - Local Voice: faster-whisper + edge-tts                   |
+-------------------------------------------------------------+
```

---

## 2. Streaming Engine (v4.5)

### How True Async Token Streaming Works
The streaming engine connects directly to Gemini's `:streamingGenerateContent` REST endpoint using `httpx.AsyncClient` with connection pooling (10 keepalive connections, 20 max connections).

```
User Prompt ---> Security Policy Check ---> Model Capability Routing
                                                   |
                                                   v
SSE Stream <--- SSE Event Formatter <--- Gemini Streaming Chunks
```

1. **Prompt Ingestion**: Incoming prompts pass through the security filter (`security/`).
2. **Model Capability Routing**: Inspects model metadata (`gemini-2.5-flash`, `gemini-1.5-pro`) and routes based on context window, multimodal needs, or tool support.
3. **Chunk-by-Chunk SSE**: Chunks arrive as JSON arrays. The parser reads `candidates[0].content.parts[0].text` and yields Server-Sent Events (`data: {"text": "..."}`).
4. **Stream Interruption**: A `StreamCancelToken` allows instant cancellation (e.g., when the user speaks or hits escape).

---

## 3. Security Engine & Guarded Tool Execution

Every action taken by NEURA is governed by strict policies:
- **RBAC & Tool Allowlist**: Each tool (file modification, shell command, screen inspection) is checked against active policies before invocation.
- **Audit Logging**: Every command, execution result, and potential violation is recorded into the audit trail (`/api/v1/security/audit`).
- **Confirmation Thresholds**: Destructive actions (deletions, system changes) require explicit confirmation.

---

## 4. RAG Knowledge Pipeline & Assistant

The Knowledge Assistant provides semantic question answering over indexed documents:
1. **Document Processing**: Ingestion of PDFs, Markdown, text, and source code.
2. **Embeddings**: Generated using Google's embedding model (`text-embedding-004`).
3. **pgvector Storage**: Vectors are indexed using HNSW/IVFFlat for millisecond cosine-similarity retrieval.
4. **Context Augmentation**: Retrieved context chunks are injected into the prompt alongside citations.

---

## 5. Web App Structure (`apps/web`)

Built with Next.js 14 and Tailwind CSS:
- `/chat`: Interactive conversational interface with SSE streaming and tool-call rendering.
- `/agents`: Agent lifecycle management (start, pause, stop) and status telemetry.
- `/files`: Document library with drag-and-drop upload and indexing triggers.
- `/knowledge`: Collection and vector dimension configuration.
- `/knowledge/assistant`: Dedicated RAG Q&A interface with source attribution.
- `/security`: Real-time audit log viewer and security policy monitor.
- `/performance`: Telemetry dashboard displaying TTFT, throughput, and engine latency.
