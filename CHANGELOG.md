# Changelog

All notable changes to the NEURA AI Platform will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [4.5] - 2024-12-20

### Added
- Dynamic Island HUD bar with particle system and voice activation
- Performance dashboard at `/app/performance` with real-time latency monitoring
- Knowledge Assistant at `/app/knowledge/assistant` with RAG semantic search
- Design System documentation (`docs/DESIGN_SYSTEM.md`)
- 32+ system tools registered in NEURA brain for comprehensive control
- Security engine with policy enforcement and audit logging
- Cross-thread signal handling with `Qt.ConnectionType.QueuedConnection`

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