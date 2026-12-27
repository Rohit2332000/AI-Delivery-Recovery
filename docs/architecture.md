
# Dellivery AI Delivery Recovery Agent — Architecture

## 1. System Overview

Dellivery AI Delivery Recovery Agent is an AI-powered delivery recovery system designed to handle Non-Delivery Reports (NDRs), communicate with customers, execute recovery workflows, and synchronize outcomes with the Transport Management System (TMS).

The backend uses FastAPI, LangGraph, SQLAlchemy, and PostgreSQL. The AI agent identifies customer intent, collects missing information, validates requests, and invokes the appropriate recovery workflow.

## 2. High-Level Architecture

```text
                 TMS Sandbox
                     |
             NDR Webhook / Polling
                     |
                     v
              FastAPI Backend
                     |
                NDR Service
                     |
             PostgreSQL Database
                     |
                     v
              Delivery Agent
                 LangGraph
                     |
       +-------------+-------------+
       |             |             |
   Detect Intent  Collect Info  Validate Request
       |             |             |
       +-------------+-------------+
                     |
              Execute Recovery
                     |
       +-------------+-------------+
       |             |             |
   Reattempt    Address Update   Prepaid
       |             |             |
       +-------------+-------------+
                     |
                TMS Write-back
                     |
              Shipment Timeline
                     |
               Ops Dashboard
```

## 3. Backend Architecture

The backend is organized into the following layers.

### 3.1 API Layer — `app/api/`

Responsible for exposing application endpoints.

- `routes/webhooks.py` — TMS webhook ingestion.
- `routes/conversations.py` — Customer conversation and message operations.
- `routes/shipments.py` — Shipment-related operations.
- `routes/dashboard.py` — Dashboard analytics.
- `routes/analytics.py` — Analytics endpoints.
- `routes/health.py` — Health checks.
- `router.py` — API router registration.

### 3.2 AI Agent Layer — `app/agents/`

The LangGraph-based agent manages customer recovery conversations.

Main components:

- `delivery_agent.py` — Agent orchestration.
- `graph.py` — LangGraph workflow definition.
- `intent_classifier.py` — Customer intent classification.
- `prompts.py` — AI prompts and instructions.
- `response_generator.py` — Customer-facing response generation.
- `state.py` — Conversation state management.

Agent nodes:

- `detect_intent.py`
- `collect_information.py`
- `validate_request.py`
- `execute_recovery.py`
- `generate_response.py`
- `human_handover.py`

### 3.3 Recovery Workflow Layer — `app/workflows/`

Contains specialized business workflows.

- `reattempt.py` — Delivery reattempt scheduling.
- `address_correction.py` — Address correction and serviceability validation.
- `prepaid_conversion.py` — COD-to-prepaid conversion.
- `rto.py` — Return-to-origin handling.
- `opt_out.py` — Customer opt-out handling.
- `conversation_resolution.py` — Conversation resolution.

### 3.4 Service Layer — `app/services/`

Contains application business logic.

- `ndr_service.py` — NDR ingestion and persistence.
- `conversation_service.py` — Conversation management.
- `notification_service.py` — Initial messages and reminders.
- `recovery_service.py` — Recovery execution support.
- `polling_service.py` — Periodic TMS NDR polling.
- `human_handover_service.py` — Operator handover.
- `analytics_service.py` — Dashboard analytics.
- `shipment_event_service.py` — Shipment event timeline.
- `shipment_service.py` — Shipment operations.
- `idempotency_service.py` — Duplicate recovery action prevention.
- `validation_service.py` — Business validation.

### 3.5 Integration Layer — `app/integrations/`

- `tms_client.py` — Communicates with the external TMS sandbox.
- Handles API requests, rate limiting, retries, pagination support, and recovery write operations.

### 3.6 Core Layer — `app/core/`

Cross-cutting application functionality:

- `exceptions.py` — Application exceptions.
- `idempotency.py` — Idempotency utilities.
- `logging.py` — Logging configuration.
- `pii_masking.py` — Personally identifiable information masking.
- `rate_limiter.py` — Request rate limiting.
- `retry.py` — Retry and backoff utilities.
- `security.py` — Security utilities.

### 3.7 Data Layer

The application uses PostgreSQL with SQLAlchemy asynchronous database access.

Main models:

| Model | Responsibility |
|---|---|
| Customer | Customer information and preferences |
| Shipment | Shipment and delivery information |
| NDR | Non-Delivery Report records |
| Conversation | Customer conversation state |
| Message | Conversation message history |
| RecoveryAction | Recovery operation tracking |
| ShipmentEvent | Shipment event timeline |
| Operator | Human operator information |
| AuditLog | Audit records |

Database configuration and session management are located in `app/database/`.

### 3.8 Schemas and Utilities

- `app/schemas/` — Pydantic request and response schemas.
- `app/utils/` — Constants, date/time helpers, and language utilities.
- `app/config.py` — Application configuration.
- `app/dependencies.py` — FastAPI dependencies.
- `app/main.py` — Application entry point.

## 4. Main Processing Flow

1. TMS reports a failed delivery through a webhook or polling.
2. The NDR service validates and stores the event.
3. Customer, shipment, and conversation records are created or retrieved.
4. The notification service creates the initial customer-facing message.
5. The customer responds through the web chat interface.
6. The LangGraph agent identifies intent and determines the next action.
7. The agent collects missing information and validates the request.
8. The appropriate recovery workflow executes.
9. The TMS client communicates the recovery outcome to the TMS.
10. Recovery actions and shipment events are persisted.
11. The conversation and dashboard reflect the updated outcome.

## 5. Reliability and Safety

The architecture includes:

- Asynchronous database operations.
- TMS request rate limiting.
- Retry and exponential backoff for eligible requests.
- Idempotency protection for recovery actions.
- Reconciliation for uncertain reattempt write outcomes.
- PII masking utilities.
- Customer opt-out handling.
- Human handover for cases requiring operator assistance.
- Shipment event history for operational traceability.

## 6. Customer Communication

The current notification service supports web chat message persistence and multilingual templates:

- English
- Hindi
- Hinglish
- Tamil

It also supports an initial notification and a one-time reminder when the customer has not replied.

## 7. Technology Stack

| Component | Technology |
|---|---|
| Backend API | Python, FastAPI |
| AI orchestration | LangGraph |
| LLM integration | LangChain, Groq |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Validation | Pydantic |
| External integration | TMS REST API |
| Observability | LangSmith |
| Deployment support | Docker |

## 8. Architecture Objective

The architecture separates API handling, AI orchestration, business workflows, external integrations, and persistence.

This separation makes recovery operations easier to maintain, test, and extend while keeping TMS communication and customer-facing AI interactions independently manageable.
