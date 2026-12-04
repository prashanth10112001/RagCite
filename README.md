# RagCite — AI Knowledge Assistant

A full-stack Retrieval-Augmented Generation (RAG) application that enables users to upload documents, perform hybrid information retrieval, and generate context-aware answers with traceable source citations.

RagCite combines semantic vector search, PostgreSQL full-text search, reciprocal rank fusion, and multi-provider LLM orchestration to deliver document-grounded conversational AI.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs)
![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-484%20Passing-brightgreen)
![Backend Coverage](https://img.shields.io/badge/Backend%20Coverage-94.76%25-brightgreen)
![Frontend Coverage](https://img.shields.io/badge/Frontend%20Coverage-87.66%25-brightgreen)

## Overview

Large Language Models can generate convincing answers without reliable supporting evidence. RagCite addresses this limitation by retrieving relevant information from user-uploaded documents before generating responses.

The application provides isolated knowledge workspaces, multi-format document ingestion, hybrid retrieval, conversational query rewriting, real-time answer streaming, citation validation, and persistent conversation history.

When retrieved evidence is insufficient, the system is designed to refuse unsupported questions rather than generate ungrounded answers.

## Key Features

### Document Management

- Upload PDF, DOCX, TXT, Markdown, and CSV documents.
- Background document processing with ingestion status tracking.
- Document extraction, overlapping text chunking, and embedding generation.
- SHA-256-based duplicate document detection.
- File format, file size, and extracted-content validation.
- Workspace-scoped document management.

### Hybrid Information Retrieval

- Semantic search using 768-dimensional BGE embeddings.
- PostgreSQL full-text search using GIN indexes.
- Approximate nearest-neighbor vector search using pgvector HNSW indexes.
- Weighted Reciprocal Rank Fusion (RRF).
- Configurable retrieval weights, similarity thresholds, and top-k results.
- Optional relaxed keyword retrieval.
- Conversational query rewriting for follow-up questions.

### Retrieval-Augmented Generation

- Gemini as the primary LLM provider.
- Groq as the fallback LLM provider.
- Provider abstraction with retries, timeouts, and fallback handling.
- Context-budget-aware prompt construction.
- Real-time Server-Sent Events (SSE) streaming.
- Citation validation and normalization.
- Interactive citation inspection with original document excerpts.
- Evidence-based refusal for unsupported questions.
- Persistent conversation history.

### Authentication and Security

- JWT-based authentication.
- Argon2 password hashing.
- HttpOnly and SameSite session cookies.
- Workspace-level resource authorization.
- Server-side Next.js API proxy.
- Trusted-origin validation and endpoint allowlisting.
- Prompt injection detection.
- Request rate limiting.
- Chat and ingestion concurrency limits.
- Sanitized API errors and security response headers.

### Reliability and Observability

- Structured application logging.
- Request correlation IDs.
- Health and readiness endpoints.
- Database connection pooling.
- SSE heartbeats and stream cleanup.
- Interrupted document and conversation recovery.
- Docker health checks and ordered service startup.
- Automated database migrations using Alembic.

## System Architecture

```mermaid
flowchart TD
    U[User Browser] --> F[Next.js Frontend]
    F --> P[Server-side API Proxy]
    P --> B[FastAPI Backend]

    B --> A[Authentication and Authorization]
    B --> I[Document Ingestion]
    B --> R[RAG Orchestrator]

    I --> L[Document Loaders]
    L --> C[Text Chunking]
    C --> E[FastEmbed BGE Model]
    E --> DB[(PostgreSQL + pgvector)]

    R --> Q[Conversational Query Rewriting]
    Q --> S[Semantic Search]
    Q --> K[Full-text Search]

    S <--> DB
    K <--> DB

    S --> RR[Weighted Reciprocal Rank Fusion]
    K --> RR

    RR --> CT[Context Construction]
    CT --> LM[LLM Provider Manager]

    LM --> G[Gemini - Primary]
    LM --> GR[Groq - Fallback]

    G --> CV[Citation Validation]
    GR --> CV

    CV --> H[Conversation Persistence]
    H --> DB
    CV --> SSE[SSE Streaming]
    SSE --> F
```

The frontend communicates with the backend through a server-side API proxy, keeping authentication tokens and LLM credentials away from browser-accessible JavaScript.

PostgreSQL stores users, workspaces, documents, embeddings, conversations, and messages.

## RAG Pipeline

```mermaid
flowchart LR
    A[User Question] --> B[Query Rewriting]
    B --> C[Hybrid Retrieval]
    C --> D[RRF Ranking]
    D --> E{Sufficient Evidence?}
    E -->|No| F[Safe Refusal]
    E -->|Yes| G[Context Construction]
    G --> H[LLM Generation]
    H --> I[Citation Validation]
    I --> J[Persist and Complete Response]
```

Document ingestion and question answering are separated into independent workflows.

During ingestion, documents are extracted, chunked, embedded, and indexed. During question answering, relevant chunks are retrieved and ranked before being supplied to the language model.

Generated answers are streamed to the client. Citation validation is performed before the finalized response is persisted and completed.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL 16, pgvector |
| ORM | SQLAlchemy 2.x |
| Database Driver | Psycopg 3 |
| Database Migrations | Alembic |
| Embeddings | FastEmbed, ONNX Runtime, BAAI/bge-base-en-v1.5 |
| Semantic Retrieval | Cosine similarity, HNSW |
| Keyword Retrieval | PostgreSQL full-text search, GIN |
| Ranking | Weighted Reciprocal Rank Fusion |
| LLM Providers | Google Gemini, Groq |
| Streaming | Server-Sent Events |
| Authentication | JWT, Argon2, HttpOnly cookies |
| Backend Testing | Pytest, pytest-cov, FastAPI TestClient |
| Frontend Testing | Vitest, React Testing Library |
| Browser Testing | Playwright |
| Code Quality | Ruff, ESLint, TypeScript |
| Infrastructure | Docker, Docker Compose |
| Continuous Integration | GitHub Actions |

## Supported Document Formats

| Format | Extension |
|---|---|
| Portable Document Format | `.pdf` |
| Microsoft Word | `.docx` |
| Plain Text | `.txt` |
| Markdown | `.md` |
| Comma-Separated Values | `.csv` |

The default maximum file upload size is 10 MB.

Document chunks retain source metadata, such as page numbers, line ranges, headings, or row references, depending on the original document format.

## Project Structure

```text
RagCite/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── middleware/
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── llm/
│   │   │   └── loaders/
│   │   ├── utils/
│   │   └── main.py
│   ├── migrations/
│   ├── scripts/
│   ├── tests/
│   │   └── integration/
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── pytest.ini
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── lib/
│   │   └── types/
│   ├── tests/
│   │   ├── unit/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── routes/
│   │   └── e2e/
│   ├── package.json
│   ├── vitest.config.mts
│   ├── playwright.config.ts
│   └── Dockerfile
├── eval/
│   ├── datasets/
│   ├── documents/
│   ├── scripts/
│   ├── results/
│   └── README.md
├── docker/
│   └── postgres/
├── docs/
│   └── testing.md
├── .github/
│   └── workflows/
│       └── ci.yml
├── .env.example
├── .env.container.example
├── docker-compose.yml
├── docker-compose.test.yml
├── docker-compose.container.yml
└── README.md
```

## Getting Started

### Prerequisites

- Git
- Docker Engine or Docker Desktop
- Docker Compose
- Python 3.14 for native backend development
- Node.js 26 and npm for native frontend development
- A valid Gemini or Groq API key

The project has been developed and tested using Python 3.14.10 and Node.js 26.13.1.

### Option 1: Run with Docker Compose

Docker Compose is the recommended way to run the complete application.

#### 1. Clone the repository

Clone this repository using Git and navigate to its root directory.

#### 2. Configure the environment

```bash
cp .env.container.example .env.container
```

Generate a database password and JWT secret using a cryptographically secure random generator.

```bash
python -c "import secrets; print(secrets.token_hex(24))"
python -c "import secrets; print(secrets.token_hex(32))"
```

Update `.env.container` with:

- Generated PostgreSQL password.
- Generated JWT secret.
- Gemini API key.
- Groq API key, if using fallback.

Keep actual environment files and credentials private.

#### 3. Build and start the application

```bash
docker compose \
  --env-file .env.container \
  -f docker-compose.container.yml \
  up --build -d --wait --wait-timeout 900
```

Docker Compose manages:

1. PostgreSQL initialization.
2. pgvector extension initialization.
3. Alembic database migrations.
4. Backend startup and embedding initialization.
5. Backend readiness checks.
6. Frontend startup.

The first startup downloads the embedding model into a persistent Docker volume.

#### 4. Access the application

| Service | URL |
|---|---|
| RagCite UI | http://localhost:3200 |
| Backend API | http://127.0.0.1:8200 |
| Swagger Documentation | http://127.0.0.1:8200/docs |
| Health Endpoint | http://127.0.0.1:8200/health |
| Readiness Endpoint | http://127.0.0.1:8200/ready |

Use the configured frontend origin when accessing the application.

#### 5. Stop the application

```bash
docker compose \
  --env-file .env.container \
  -f docker-compose.container.yml \
  stop
```

Named Docker volumes preserve database records and embedding model files.

Do not remove persistent volumes unless you intentionally want to delete their contents.

### Option 2: Native Development

#### 1. Configure backend environment

From the repository root:

```bash
cp .env.example .env
```

Update `.env` with a secure JWT secret and your LLM API credentials.

#### 2. Start PostgreSQL

```bash
docker compose up -d --wait
```

#### 3. Configure the backend

```bash
cd backend

python -m venv .venv
```

Activate the virtual environment.

Windows Bash:

```bash
source .venv/Scripts/activate
```

Linux or macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Apply database migrations:

```bash
python -m alembic upgrade head
```

Start FastAPI:

```bash
python -m uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000 \
  --reload
```

#### 4. Configure the frontend

Open a separate terminal from the repository root.

```bash
cd frontend

npm ci

cp .env.example .env.local
```

Frontend environment configuration:

```dotenv
BACKEND_URL=http://127.0.0.1:8000
APP_ORIGIN=http://localhost:3000
SESSION_COOKIE_SECURE=false
SESSION_MAX_AGE_SECONDS=3600
```

Start Next.js:

```bash
npm run dev
```

Open http://localhost:3000.

## Application Workflow

1. Register and authenticate.
2. Create a knowledge workspace.
3. Upload one or more supported documents.
4. Wait for document processing to complete.
5. Open the workspace chat interface.
6. Ask questions about the uploaded documents.
7. Inspect generated answers and their source citations.
8. Ask follow-up questions using conversation context.
9. Reopen previously saved conversations.

## API Reference

Interactive API documentation is available through FastAPI Swagger UI.

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Register a user |
| POST | `/api/auth/login` | Authenticate a user |
| GET | `/api/auth/me` | Retrieve authenticated user |

### Workspaces

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/workspaces` | List workspaces |
| POST | `/api/workspaces` | Create workspace |
| GET | `/api/workspaces/{workspace_id}` | Retrieve workspace |
| DELETE | `/api/workspaces/{workspace_id}` | Delete workspace |

### Documents

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/workspaces/{workspace_id}/documents` | Upload document |
| GET | `/api/workspaces/{workspace_id}/documents` | List documents |
| GET | `/api/documents/{document_id}/status` | Retrieve processing status |
| DELETE | `/api/documents/{document_id}` | Delete document |

### Retrieval and Chat

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/workspaces/{workspace_id}/search` | Execute document retrieval |
| POST | `/api/workspaces/{workspace_id}/chat` | Generate streamed RAG answer |
| GET | `/api/workspaces/{workspace_id}/conversations` | List conversations |
| GET | `/api/conversations/{conversation_id}` | Retrieve conversation history |
| DELETE | `/api/conversations/{conversation_id}` | Delete conversation |

### System Health

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Application health |
| GET | `/ready` | Database readiness |

## RAG Evaluation and Performance

RagCite includes a dedicated evaluation framework for measuring retrieval effectiveness, answer quality, citation behavior, and response latency.

The evaluation corpus contains five documents producing 1,660 indexed chunks. The benchmark consists of 50 questions, including answerable questions, unsupported questions, and additional behavioral scenarios.

### Retrieval Evaluation

Results from 35 retrieval benchmark questions:

| Metric | Semantic | Keyword | Hybrid |
|---|---:|---:|---:|
| Hit@1 | 65.71% | 14.29% | 65.71% |
| Hit@3 | 80.00% | 28.57% | 80.00% |
| Hit@5 | 82.86% | 28.57% | 82.86% |
| Mean Reciprocal Rank | 0.7295 | 0.2048 | 0.7248 |
| Median latency | 40.87 ms | 7.76 ms | 43.96 ms |
| P95 latency | 45.97 ms | 9.90 ms | 53.40 ms |

The final hybrid configuration was selected after comparing multiple retrieval experiments.

Semantic search achieved a slightly higher MRR in this benchmark, while the hybrid configuration retains lexical matching alongside semantic retrieval.

### End-to-End RAG Evaluation

| Metric | Result |
|---|---:|
| Benchmark questions | 50 |
| Completed responses | 49 |
| Completion rate | 98% |
| Assistant-assisted answer correctness | 83.67% |
| Median end-to-end response latency | 2.04 seconds |
| P95 end-to-end response latency | 7.38 seconds |
| Median time to first token | 1.81 seconds |
| P95 time to first token | 7.25 seconds |

These results reflect a controlled evaluation against the project corpus and selected model configuration. They are not production traffic measurements or service-level guarantees.

Answer-quality assessment was assistant-assisted and has not been independently human-validated. Citation resolution alone does not establish factual correctness.

Evaluation scripts, datasets, experiment results, and detailed reports are available in the [eval directory](./eval/).

## Automated Testing

RagCite uses layered automated testing to verify application correctness, database integration, security boundaries, streaming behavior, and browser workflows.

| Test Suite | Passing Tests |
|---|---:|
| Backend unit tests | 194 |
| PostgreSQL integration tests | 149 |
| Frontend Vitest tests | 130 |
| Playwright browser tests | 11 |
| **Total** | **484** |

### Code Coverage

| Metric | Coverage |
|---|---:|
| Backend statement coverage | 94.76% |
| Frontend statement coverage | 87.66% |
| Frontend branch coverage | 88.98% |
| Frontend function coverage | 74.69% |
| Frontend line coverage | 87.95% |

Backend coverage is measured using pytest-cov. Frontend coverage is measured using Vitest with the V8 coverage provider and is scoped to selected application modules.

### Run Backend Unit Tests

From the backend directory:

```bash
python -m pytest -q
```

### Run Backend Integration Tests

From the repository root:

```bash
docker compose \
  -p ragcite-testing \
  -f docker-compose.test.yml \
  up -d --wait
```

From the backend directory:

```bash
python scripts/run_integration_tests.py -q
```

Stop the isolated test database after testing:

```bash
docker compose \
  -p ragcite-testing \
  -f docker-compose.test.yml \
  down
```

Run the final command from the repository root.

### Run Frontend Tests

From the frontend directory:

```bash
npm ci
npm test
npm run test:coverage
```

### Run Browser Tests

```bash
npx playwright install chromium
npm run test:e2e
```

### Code Quality Checks

Backend:

```bash
ruff check app tests scripts
```

Frontend:

```bash
npm run typecheck
npm run lint
npm run build
```

The automated tests use deterministic embedding and LLM test doubles where appropriate. PostgreSQL integration tests execute against a real isolated pgvector-enabled database.

Playwright tests execute the actual Next.js application in Chromium against a dedicated mock HTTP backend.

Live-model behavior is evaluated separately through the RAG evaluation framework.

See [Testing Documentation](./docs/testing.md) for additional details.

## Docker and Continuous Integration

The application uses separate backend and frontend Docker images with non-root runtime users.

The frontend uses a multi-stage Docker build and Next.js standalone production output.

### Container Features

- Separate development, testing, and containerized environments.
- Isolated Docker networking.
- Persistent PostgreSQL storage.
- Persistent embedding model cache.
- Automated database migrations.
- Service health and readiness checks.
- Runtime environment injection.
- Single-worker backend configuration.

### Verified Container Compatibility

| Platform | Backend | Frontend |
|---|---|---|
| Linux AMD64 | Build verified | Build verified |
| Linux ARM64 | Build and native imports verified | Build verified |

ARM64 verification was conducted using emulated builds on an x86-64 development machine. Native ARM64 production inference has not yet been verified.

### Image Measurements

| Image | Local disk usage | Content size |
|---|---:|---:|
| Backend | 1 GB | 260 MB |
| Frontend | 400 MB | 95.8 MB |

### GitHub Actions

The CI workflow automatically performs:

- Backend dependency installation and integrity checks.
- Ruff linting.
- Backend unit and PostgreSQL integration testing.
- Frontend TypeScript and ESLint verification.
- Vitest testing and coverage generation.
- Playwright browser testing.
- Next.js production compilation.
- Backend and frontend Docker image builds.
- Native dependency import verification.
- Test report artifact collection.

Coverage regression thresholds are enforced at 90% for backend statements and 85% for frontend statements, with additional frontend branch, function, and line thresholds.

The GitHub Actions workflow is available at [.github/workflows/ci.yml](./.github/workflows/ci.yml).

## Engineering Design Decisions

| Decision | Rationale |
|---|---|
| PostgreSQL with pgvector | Unified relational data and vector retrieval without a separate vector database |
| Local embedding generation | Reduce external embedding API dependency and cost |
| Hybrid retrieval | Combine semantic similarity with lexical matching |
| Reciprocal Rank Fusion | Combine rankings from different retrieval methods |
| Multi-provider LLM abstraction | Reduce dependency on a single generation provider |
| SSE instead of WebSockets | Support incremental server-to-client answer delivery |
| Server-side frontend proxy | Keep authentication tokens out of browser-accessible JavaScript |
| Background ingestion | Avoid blocking upload requests during document processing |
| Single backend worker | Preserve process-local concurrency and rate-limiting behavior |
| Persistent Docker volumes | Preserve database records and downloaded embedding models |
| Deterministic test doubles | Enable repeatable testing without consuming external API quotas |

## Known Limitations

- The current backend uses in-process background tasks rather than a durable distributed job queue.
- Rate limiting and concurrency management are process-local.
- Horizontal backend scaling requires additional coordination.
- Retrieval effectiveness depends on document quality, chunking, and embedding performance.
- Citation validity does not guarantee factual accuracy.
- Prompt injection detection is a defensive measure, not a complete security guarantee.
- Cross-browser automation currently targets Chromium.
- Peak-load performance and distributed failure scenarios have not been exhaustively tested.
- Public cloud deployment and production infrastructure validation remain pending.

## Project Status

| Milestone | Status |
|---|---|
| Backend implementation | Complete |
| Frontend implementation | Complete |
| RAG pipeline | Complete |
| Hybrid retrieval evaluation | Complete |
| Security and reliability hardening | Complete |
| Automated testing | Complete |
| Docker containerization | Complete |
| GitHub Actions CI | Complete |
| Local containerized verification | Complete |
| Public cloud deployment | Pending |

The application is fully implemented and locally runnable using Docker Compose. Public deployment remains a separate infrastructure milestone.

## Future Improvements

- Public cloud deployment with HTTPS.
- Durable background processing with an external job queue.
- Distributed rate limiting and resource coordination.
- Heading-aware and structure-aware document chunking.
- Advanced retrieval reranking.
- Expanded evaluation datasets and independent human review.
- Production monitoring, alerting, and database backup automation.
- Load testing and horizontal scaling.

## Author

Developed as a software engineering portfolio project demonstrating backend development, AI application engineering, database design, full-stack integration, automated testing, containerization, and continuous integration.