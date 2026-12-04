# RagCite — Automated Testing

## Overview

RagCite uses a layered automated testing strategy covering backend business logic, PostgreSQL integration, frontend components, server-side security boundaries, and browser workflows.

## Test Results

| Test Suite | Passing Tests |
|---|---:|
| Backend unit tests | 194 |
| Backend integration tests | 149 |
| Frontend Vitest tests | 130 |
| Playwright browser tests | 11 |
| **Total** | **484** |

## Code Coverage

| Metric | Coverage |
|---|---:|
| Backend statement coverage | 94.76% |
| Frontend statement coverage | 87.66% |
| Frontend branch coverage | 88.98% |
| Frontend function coverage | 74.69% |
| Frontend line coverage | 87.95% |

Backend coverage is measured using pytest-cov. Frontend coverage is measured using Vitest and the V8 coverage provider. Frontend coverage is scoped to selected utilities, hooks, components, and API route handlers.

## Backend Testing

The backend test suite uses Pytest, FastAPI TestClient, and an isolated PostgreSQL 16 database with pgvector.

Integration tests execute real application routing, database transactions, document ingestion, hybrid retrieval, workspace authorization, conversation persistence, citation validation, and RAG orchestration.

External embedding generation and LLM responses are replaced with deterministic test doubles. Provider adapter tests execute the actual adapters with mocked SDK clients.

### Run Backend Unit Tests

From the backend directory:

```bash
python -m pytest -q
```

### Run Backend Integration Tests

From the repository root:

```bash
docker compose -p ragcite-testing -f docker-compose.test.yml up -d --wait
```

From the backend directory:

```bash
python scripts/run_integration_tests.py -m integration -q
```

### Generate Combined Backend Coverage

```bash
python -m pytest --cov=app --cov-report=term -q

python scripts/run_integration_tests.py \
  -m integration \
  --cov=app \
  --cov-append \
  --cov-report=term-missing \
  --cov-report=html \
  --cov-report=xml \
  -q
```

Coverage reports are generated in `backend/htmlcov/` and `backend/coverage.xml`.

## Frontend Testing

Frontend tests use Vitest, React Testing Library, jsdom, and Playwright.

The Vitest suite covers utility functions, API clients, SSE parsing, authentication, session handling, citation rendering, chat state management, and backend proxy security.

Playwright executes browser workflows using Chromium, the actual Next.js application, and a dedicated mock HTTP backend.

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

### Static Analysis and Production Build

```bash
npm run typecheck
npm run lint
npm run build
```

## Test Isolation

Backend integration tests use a dedicated PostgreSQL database named `ragcite_test` on port 5433.

Database URL checks prevent the test fixtures from intentionally operating against the normal development database. Test records are removed through cascading foreign keys after each integration test.

Frontend browser tests use a mock HTTP backend on port 8101 and a Next.js test server on port 3100.

The automated test suite does not require live Gemini or Groq API credentials.

## Verified Security and Reliability Behaviors

- Authentication and JWT validation.
- Workspace, document, retrieval, and conversation isolation.
- HTTP request rate limiting.
- Chat and ingestion concurrency limits.
- File format and size validation.
- Provider retries and fallback.
- Citation normalization and invalid citation handling.
- Sanitized application error responses.
- HttpOnly session cookies and origin validation.
- Backend proxy route allowlisting.
- SSE streaming and generator cleanup.
- Interrupted job recovery.

## Known Testing Limitations

- Statement coverage does not establish complete branch or path coverage.
- Embedding inference and live provider responses are mocked in automated tests.
- Browser workflows use a mock backend rather than the complete deployed system.
- Firefox and WebKit testing are not included.
- Real network disconnects and simultaneous request races are not exhaustively tested.
- Recovery tests exercise recovery transactions rather than actual process crashes.
- Load testing and distributed resource management are outside the MVP scope.

Live-model retrieval and answer quality are evaluated separately through the RagCite evaluation framework.

Deployment smoke tests are required to verify the complete containerized production system.