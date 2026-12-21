# Changelog

All notable changes to the NEURA AI Platform will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [5.0] - 2024-12-21

### Changed
- **Major refactor**: Transformed from monolithic 2,700-line file to clean Python package structure
- **Terminal-only mode**: Removed PySide6, Dynamic Island, Next.js web app, and FastAPI backend
- **Package structure**: Now organized as proper `neura/` Python package with submodules:
  - `neura/cli.py` - Terminal interface
  - `neura/runtime.py` - NEURABrain singleton for session management
  - `neura/config.py` - Model and configuration constants
  - `neura/llm/` - Language model integration
  - `neura/tools/` - 32+ system tools with safety rules
  - `neura/security/` - Policy engine and audit logging
- **Clean dependencies**: Removed PySide6, FastAPI, and web framework dependencies

### Removed
- Desktop App (PySide6/Dynamic Island)
- Terminal Brain standalone script
- Web App (Next.js 14)
- API Server (FastAPI with SSE)
- All GUI interfaces

### Added
- 32+ system tools: sysinfo, run, calculator, take_screenshot, read_file, search_my_documents, etc.
- Security engine with gated() decorators, policy engine, and audit logging
- Streaming support via Google Gemini API

## [4.5] - 2024-12-20

### Added
- Performance dashboard at `/app/performance` with real-time latency monitoring
- Knowledge Assistant at `/app/knowledge/assistant` with RAG semantic search
- Design System documentation (`docs/DESIGN_SYSTEM.md`)
- 32+ system tools registered in NEURA brain for comprehensive control
- Security engine with policy enforcement and audit logging

### Changed
- Set `gemini-2.5-flash` as default model
- Improved streaming engine with token-by-token SSE streaming
- Enhanced WebSocket client with proper error handling

### Fixed
- UpdateLayeredWindowIndirect errors in HUD background painting
- Qt animation warnings and streaming iter_text error
- Proper transparency handling with `WA_TranslucentBackground` attribute

## [4.2] - Previous Release

### Added
- Security engine implementation
- Desktop app with Dynamic Island integration
- FastAPI async REST API with SSE streaming
- PostgreSQL with pgvector extension for RAG
- Redis for caching and session management

[Unreleased]: https://github.com/pavankumar93915/neura/compare/v4.5...HEAD
[4.5]: https://github.com/pavankumar93915/neura/compare/v4.2...v4.5
[4.2]: https://github.com/pavankumar93915/neura/releases/tag/v4.2