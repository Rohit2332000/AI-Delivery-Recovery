# Dellivery AI Delivery Recovery Agent

An AI-powered delivery recovery platform that helps logistics teams resolve failed delivery attempts (NDRs) through intelligent customer conversations, automated recovery workflows, and TMS integration.

## Live Demo

- **Main application:** https://ai-delivery-recovery.vercel.app/
- **Customer chat:** https://ai-delivery-recovery.vercel.app/chat

## Project in 3 Lines

- **What it does:** Helps logistics teams recover failed deliveries by understanding customer replies, collecting required details, and initiating eligible delivery recovery actions.
- **How it is built:** Python, FastAPI, LangGraph, Groq, PostgreSQL (Neon), and a React/Vite frontend, integrated with a Transport Management System (TMS).
- **What comes next:** Complete production end-to-end validation, strengthen background polling and multi-instance reliability, and expand automated multilingual workflow evaluation.

The system uses **LangGraph, FastAPI, PostgreSQL, and LLM-powered intent detection** to understand customer responses, collect missing information, validate recovery requests, and execute eligible actions.

## 1. Problem Statement

Failed delivery attempts create additional operational costs, customer dissatisfaction, and Return-to-Origin (RTO) losses.

This project addresses the problem by providing an AI-powered recovery agent that can:

- Process Non-Delivery Reports (NDRs).
- Understand customer intent through natural-language conversations.
- Collect and validate information required for delivery recovery.
- Execute eligible recovery actions through a Transport Management System (TMS).
- Escalate sensitive or ambiguous cases for human intervention.
- Maintain conversation history and an audit trail.

## 2. Key Features

### AI-powered customer conversations

- LLM-based intent detection using LangChain and Groq.
- LangGraph workflow orchestration.
- Support for English, Hindi, Hinglish, and Tamil.
- Context-aware customer conversations.
- Information collection and request validation.

### Delivery recovery workflows

- Delivery reattempt scheduling.
- Delivery address correction.
- Prepaid conversion.
- RTO request handling with explicit customer confirmation.
- Customer opt-out handling.
- Human handover for sensitive or unsupported requests.

### TMS integration

- NDR webhook processing.
- Automatic NDR polling.
- Shipment and delivery status retrieval.
- Recovery action writeback.
- Idempotency protection for recovery operations.
- Retry handling for transient GET failures.

### Backend and operations

- FastAPI REST API.
- PostgreSQL persistence using SQLAlchemy.
- Alembic database migrations.
- JWT authentication.
- Conversation and message persistence.
- Shipment event tracking.
- Audit logging.
- Dashboard analytics.

## 3. Technology Stack

| Component | Technologies |
|---|---|
| Backend | Python, FastAPI |
| AI orchestration | LangChain, LangGraph |
| LLM | Groq |
| Database | PostgreSQL, SQLAlchemy, asyncpg |
| Migrations | Alembic |
| Authentication | JWT |
| API integration | HTTPX |
| Reliability | Tenacity, idempotency |
| Frontend | React, Vite |
| AI observability | LangSmith |
| Database hosting | Neon PostgreSQL |
| Backend deployment | Render |
| Frontend deployment | Vercel |
| Testing | Pytest, pytest-asyncio |

## 4. Architecture Overview

```text
Customer
   |
   v
React Frontend / Customer Conversation
   |
   v
FastAPI Backend
   |
   +--------------------------+
   |                          |
   v                          v
NDR Webhook / Polling     REST API
   |                          |
   v                          |
NDR Processing                |
   |                          |
   v                          |
LangGraph Recovery Agent <----+
   |
   +--> Intent Detection
   |
   +--> Information Collection
   |
   +--> Request Validation
   |
   +--> Human Handover (when required)
   |
   v
Recovery Workflow
   |
   v
TMS Integration
   |
   +--> Schedule Reattempt
   +--> Correct Address
   +--> Prepaid Conversion
   +--> RTO Request
   |
   v
PostgreSQL
   |
   +--> Customers
   +--> Shipments
   +--> NDR Events
   +--> Conversations
   +--> Messages
   +--> Recovery Actions
   +--> Audit Logs
   |
   v
Operations Dashboard
```

![AI Delivery Recovery Architecture](./AI%20Delivery%20Recovery%20Architecture.png)

## 5. Project Structure

```text
dellivery-recovery-agent/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/
│   │   ├── integrations/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── utils/
│   │   └── workflows/
│   │
│   ├── alembic/
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│
├── docs/
├── evaluation/
├── docker-compose.yml
├── .gitignore
├── .env.example
├── README.md
└── ARCHITECTURE.md
```

## 6. Getting Started

### Prerequisites

- Python 3.12+
- Node.js and npm
- PostgreSQL database
- Groq API key
- TMS sandbox API credentials

### Clone the repository

```bash
git clone https://github.com/<YOUR_GITHUB_USERNAME>/<YOUR_REPOSITORY_NAME>.git

cd <YOUR_REPOSITORY_NAME>
```

### Backend setup

```bash
cd backend

python -m venv venv
```

Activate the virtual environment.

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create your environment file using the template in the next section.

Run database migrations:

```bash
alembic upgrade head
```

Start the backend:

```bash
uvicorn app.main:app --reload
```

Backend:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

Health check:

```text
http://localhost:8000/health
```

### Frontend setup

Open another terminal:

```bash
cd frontend

npm install
```

Create the frontend environment file using the frontend configuration described in its source.

Start the development server:

```bash
npm run dev
```

Use the local URL printed by Vite.

## 7. Environment Configuration

Never commit real API keys, database credentials, JWT secrets, or `.env` files.

Create `backend/.env` using the following template:

```env
APP_NAME=Dellivery AI Recovery Agent
APP_ENV=development
DEBUG=True
EVAL_ENABLED=True

DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST/DATABASE

JWT_SECRET_KEY=replace_with_a_secure_random_secret

GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b

TMS_BASE_URL=https://d2fx6o52qv8n2b.cloudfront.net
TMS_API_KEY=your_tms_api_key

LANGSMITH_TRACING=False
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=dellivery-recovery-agent
```

For production, set `APP_ENV=production`, `DEBUG=False`, and use strong secrets.

The frontend API base URL must point to the deployed backend or local backend, according to the frontend's existing configuration.

## 8. Test Logins

Demo credentials must be provided through the authorized evaluation or demo setup.

| Account | Username | Password |
|---|---|---|
| Operator | [Provide authorized demo username] | [Provide authorized demo password] |
| Admin | [If supported, provide authorized admin username] | [Provide authorized admin password] |

Do not publish real production credentials.

If authentication is not seeded in the demo database, configure the required demo accounts before submission.

## 9. API Endpoints

The following application endpoints are implemented in the backend:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/api/webhooks/ndr` | Receive NDR webhook |
| GET | `/api/conversations/` | List conversations |
| GET | `/api/conversations/{conversation_id}` | Retrieve conversation |
| GET | `/api/conversations/{conversation_id}/messages` | Retrieve messages |
| POST | `/api/conversations/{conversation_id}/takeover` | Operator takeover |
| POST | `/api/conversations/{conversation_id}/resume` | Resume AI handling |
| GET | `/api/conversations/customer/access` | Customer conversation access |
| GET | `/api/conversations/customer-chat/{conversation_id}/messages` | Customer chat messages |
| POST | `/api/conversations/{conversation_id}/operator-messages` | Operator messages |
| GET | `/api/analytics/dashboard` | Analytics dashboard |
| GET | `/api/dashboard/summary` | Dashboard summary |
| GET | `/api/shipments/` | List shipments |
| GET | `/api/shipments/{awb}` | Retrieve shipment |
| GET | `/api/shipments/{awb}/timeline` | Shipment timeline |
| GET | `/api/shipments/id/{shipment_id}` | Retrieve shipment by ID |
| POST | `/api/eval/conversations` | Start an evaluation conversation using an AWB and TMS API key |
| POST | `/api/eval/conversations/{conversation_id}/messages` | Send a customer message in an evaluation conversation |

Evaluation endpoints are conditional on `EVAL_ENABLED`.

## 10. Feature Status

Status reflects implementation and verification completed so far. Deployment and full end-to-end verification must be completed before marking those items as production-ready.

| Feature | Status |
|---|---|
| FastAPI backend | Implemented and locally tested |
| LangGraph agent | Implemented |
| Intent detection | Implemented |
| Customer information collection | Implemented |
| Request validation | Implemented |
| Human handover | Implemented |
| Reattempt workflow | Implemented and tested |
| Address correction workflow | Tested with TMS sandbox |
| Prepaid conversion workflow | Implemented |
| RTO workflow | Implemented |
| Opt-out workflow | Implemented |
| NDR webhook | Implemented |
| NDR polling | Implemented locally |
| PostgreSQL persistence | Implemented |
| Neon database migration | Completed and verified |
| Dashboard APIs | Locally tested |
| Shipment APIs | Locally tested |
| Audit logging | Implemented |
| Automated test suite | Previously reported passing |
| Frontend deployment | Pending verification |
| Backend deployment | Pending verification |
| Public live demo | Pending verification |
| Production end-to-end validation | Pending |

## 11. Database

The application uses PostgreSQL for persistent operational data.

Main tables:

- `customers`
- `shipments`
- `ndr_events`
- `conversations`
- `messages`
- `recovery_actions`
- `operators`
- `audit_logs`
- `shipment_events`
- `alembic_version`

Database migrations are managed using Alembic.

## 12. Reliability and Safety

- Idempotency protection for recovery writes.
- Retry handling for transient TMS GET failures.
- No automatic retry for potentially duplicate write operations.
- Explicit customer confirmation for RTO requests.
- Human handover for sensitive or unsupported cases.
- Request validation before recovery execution.
- Audit logging for operational actions.
- Environment-based configuration for secrets.

## 13. Testing

Run the backend test suite from the backend directory:

```bash
pytest
```

For coverage:

```bash
pytest --cov=app --cov-report=term-missing
```

### Verified checks

| Check | Result |
|---|---|
| Python dependency consistency (`pip check`) | Passed |
| SQLAlchemy connection to Neon | Passed |
| Neon table migration and row-count verification | Passed |
| FastAPI startup | Passed |
| Health endpoint | Passed |
| Dashboard summary API | Passed |
| Shipment retrieval API | Passed |
| Database insert and rollback test | Passed |
| Address correction TMS sandbox flow | Passed |
| Reattempt TMS sandbox flow | Previously verified |

These are development verification results, not a claim of independent production certification.

## 14. AI Usage Log

AI tools were used as development assistance during implementation and debugging.

| Area | AI assistance |
|---|---|
| Architecture | Discussing agent workflow design and component boundaries |
| Backend development | Assistance with FastAPI, SQLAlchemy, and asynchronous patterns |
| Agent orchestration | Guidance on LangGraph state, nodes, and conditional routing |
| LLM integration | Assistance with prompt design and intent-handling logic |
| TMS integration | Debugging API integration, retries, and idempotency |
| Database | Assistance with migration, SQL queries, and connectivity debugging |
| Testing | Test-case suggestions and debugging failed tests |
| Deployment | Configuration and deployment troubleshooting |
| Documentation | README and architecture documentation drafting |

AI-generated suggestions were reviewed and tested during development. The project implementation, integration decisions, testing, and validation remain the responsibility of the developer.

## 15. Important Deployment Notes

- The backend uses Neon PostgreSQL for hosted database persistence.
- The frontend and backend are deployed separately.
- Configure production secrets through hosting-provider environment variables.
- Verify CORS configuration for the deployed frontend domain.
- The current NDR polling loop runs inside the FastAPI application process. Free hosting services may sleep when idle; continuous polling requires an always-on worker or a separate scheduled service.
- Validate all recovery write operations against the TMS sandbox before production use.

## 16. Future Improvements

- Dedicated background worker for continuous NDR polling.
- Distributed scheduling and locking for multiple backend instances.
- Enhanced monitoring and alerting.
- Expanded automated end-to-end tests.
- Improved operational analytics.
- Production-grade role and permission management.
- More robust evaluation of LLM intent detection and recovery decisions.

## 17. License

Add the appropriate license before redistributing this project. Until then, all rights are reserved by the author.

---

**Project:** Dellivery AI Delivery Recovery Agent
**Category:** Agentic AI / Logistics Automation
**Core idea:** Reduce failed delivery attempts through intelligent customer engagement and automated recovery workflows.
