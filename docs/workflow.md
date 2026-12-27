
# Dellivery AI Delivery Recovery Agent — Workflow Documentation

## 1. Overview

The Dellivery AI Delivery Recovery Agent automates the handling of Non-Delivery Reports (NDRs) by identifying delivery failures, communicating with customers, understanding their requirements, and executing appropriate recovery actions through the Transport Management System (TMS).

The workflow uses FastAPI, LangGraph, PostgreSQL, and a TMS integration to coordinate customer conversations and delivery recovery operations.

## 2. End-to-End Workflow

```text
TMS Sandbox
     |
     v
NDR Webhook / Polling
     |
     v
NDR Validation and Ingestion
     |
     v
Customer / Shipment / NDR Persistence
     |
     v
Conversation Creation
     |
     v
Initial Customer Notification
     |
     v
Customer Response
     |
     v
LangGraph Agent
     |
     v
Intent Detection
     |
     v
Information Collection
     |
     v
Request Validation
     |
     v
Recovery Action Selection
     |
     +-------------------------------+
     |              |                |
     v              v                v
 Reattempt     Address Update    Prepaid
     |              |                |
     +--------------+----------------+
                    |
                    v
               TMS Write-back
                    |
                    v
           Recovery Action Persistence
                    |
                    v
             Shipment Event Timeline
                    |
                    v
           Conversation Resolution
                    |
                    v
              Ops Dashboard
```

## 3. NDR Ingestion

NDR events enter the application through two mechanisms:

### 3.1 Webhook Ingestion

The TMS sends delivery failure events to the application's webhook endpoint.

Processing:

1. Receive the NDR payload.
2. Validate required event information.
3. Extract shipment, customer, and failure details.
4. Check for duplicate TMS event IDs.
5. Find or create the customer record.
6. Find or update the shipment record.
7. Persist the NDR event.
8. Create a shipment timeline event.
9. Create the associated customer conversation.

The NDR service handles ingestion and database persistence.

### 3.2 Polling

The polling service periodically retrieves NDR events from the TMS.

Processing:

1. Request open NDR records.
2. Retrieve paginated results.
3. Process each returned event.
4. Pass events to the NDR ingestion service.
5. Avoid duplicate processing through event identity checks.
6. Continue polling according to the configured interval.

## 4. Customer Notification

After a conversation is created, the notification service prepares the initial customer-facing message.

Supported languages:

- English
- Hindi
- Hinglish
- Tamil

The initial notification includes:

- Customer name.
- Order or AWB reference.
- Delivery failure reason.
- An invitation to resolve the delivery issue.

The notification service also:

- Checks customer opt-out status.
- Prevents duplicate initial messages.
- Records the message in the database.
- Updates the NDR status to contacted.
- Adds a customer-contacted shipment timeline event.

### 4.1 Reminder Handling

If the customer does not respond, the notification service can create one reminder after the configured delay.

Default reminder delay: 24 hours.

Reminder safeguards:

- Only one reminder per conversation.
- No reminder after a customer reply.
- No reminder for opted-out customers.
- No reminder for paused or inactive conversations.

## 5. AI Conversation Workflow

Customer messages are processed through the LangGraph-based delivery agent.

### 5.1 Intent Detection

The intent classifier identifies the customer's requirement.

Supported intents include:

- `reschedule`
- `address_correction`
- `prepaid_conversion`
- `rto_request`
- `opt_out`
- `order_not_recognized`
- `abuse`

The detected intent determines the next processing path.

### 5.2 Information Collection

The agent collects the information required for the selected recovery action.

Examples:

| Intent | Required information |
|---|---|
| Reschedule | Preferred delivery date and time slot |
| Address correction | New address and pincode |
| Prepaid conversion | Customer confirmation |
| RTO request | Explicit customer confirmation |
| Opt-out | Opt-out request |

The agent maintains conversation state so that customers do not need to repeat previously supplied information unnecessarily.

### 5.3 Request Validation

Before executing a recovery action, the application validates the collected information.

Examples:

- Reschedule date validation.
- Time-slot validation.
- Pincode serviceability checks.
- Required address information.
- Explicit confirmation for sensitive actions.

Invalid or incomplete requests are returned to the information-collection stage.

## 6. Recovery Workflows

The application uses separate workflows for different recovery operations.

### 6.1 Delivery Reattempt

File: `app/workflows/reattempt.py`

Processing:

1. Receive the requested delivery date and slot.
2. Validate the request.
3. Create or retrieve the idempotent recovery action.
4. Check whether an earlier action already exists.
5. Reconcile uncertain write outcomes against the TMS.
6. Submit the reattempt request when safe.
7. Persist the recovery result.
8. Record the shipment timeline event.
9. Generate a customer-facing response.

### 6.2 Address Correction

File: `app/workflows/address_correction.py`

Processing:

1. Collect the corrected delivery address.
2. Collect the new pincode.
3. Validate the address information.
4. Check pincode serviceability through the TMS.
5. Update the shipment address when eligible.
6. Persist the recovery action.
7. Record the shipment timeline event.
8. Confirm the result to the customer.

### 6.3 Prepaid Conversion

File: `app/workflows/prepaid_conversion.py`

Processing:

1. Identify the customer's prepaid conversion intent.
2. Obtain the required confirmation.
3. Validate conversion eligibility.
4. Submit the conversion request through the TMS.
5. Persist the outcome.
6. Communicate the result to the customer.

### 6.4 RTO Request

File: `app/workflows/rto.py`

Processing:

1. Identify the customer's RTO request.
2. Obtain explicit confirmation.
3. Validate eligibility.
4. Submit the RTO request to the TMS.
5. Record the outcome.
6. Communicate the result.

### 6.5 Opt-out

File: `app/workflows/opt_out.py`

Processing:

1. Detect the customer's opt-out request.
2. Update the customer's opt-out status.
3. Prevent further automated notifications.
4. Record the relevant event.
5. Provide an appropriate confirmation.

## 7. TMS Integration and Reliability

The TMS client is responsible for communication with the external TMS API.

Reliability mechanisms include:

- Request rate limiting.
- Exponential backoff with jitter.
- Retry handling for eligible GET requests.
- Pagination support through the polling service.
- Idempotency keys for recovery writes.
- No automatic retry of uncertain write requests.
- Reconciliation of uncertain reattempt outcomes.

These mechanisms help prevent duplicate recovery actions and improve resilience against temporary TMS failures.

## 8. Human Handover

The application supports human operator handover for conversations requiring manual assistance.

Examples include:

- Abusive messages.
- Unrecognized orders.
- Cases requiring human judgment.
- Situations where automated recovery cannot safely proceed.

The handover service:

1. Records the handover reason.
2. Updates the conversation's handover state.
3. Pauses automated AI responses.
4. Assigns or makes the conversation available for operator handling.

## 9. Conversation Resolution

The conversation resolution workflow manages the completion of recovery conversations.

A conversation can reach a terminal state after:

- A successful recovery action.
- A confirmed RTO request.
- A customer refusal.
- An opt-out request.
- Another supported closure condition.

The application maintains conversation status, messages, recovery actions, and shipment events for operational tracking.

## 10. Shipment Event Timeline

Every important shipment operation can be represented through the shipment event history.

Examples include:

- NDR received.
- Customer contacted.
- Customer reminder.
- Reattempt scheduled.
- Address updated.
- Prepaid conversion.
- RTO confirmed.
- Recovery action outcome.

The timeline provides an operational history of the delivery recovery process.

## 11. Operations Dashboard

The dashboard provides visibility into recovery operations.

Analytics include:

- Total shipments.
- Total NDR events.
- Open NDRs.
- Resolved NDRs.
- Pending recovery actions.
- Successful recovery actions.
- Failed recovery actions.
- Recovery rate.
- Daily recovery metrics.
- Recovery breakdown by action type.

Date filters allow analytics to be examined over a selected reporting period.

## 12. Data Persistence

PostgreSQL stores the application's operational records.

Important entities:

| Entity | Purpose |
|---|---|
| Customer | Customer information and preferences |
| Shipment | Shipment details |
| NDR | Delivery failure records |
| Conversation | Customer conversation state |
| Message | Customer and assistant messages |
| RecoveryAction | Recovery operation records |
| ShipmentEvent | Shipment event history |
| Operator | Human operator records |
| AuditLog | Audit information |

SQLAlchemy asynchronous sessions are used for database operations.

## 13. Security and Customer Safety

The workflow incorporates the following safeguards:

- PII masking utilities.
- Customer opt-out handling.
- Explicit confirmation for sensitive actions.
- Human handover when automated processing is unsuitable.
- No automatic retry of uncertain TMS write requests.
- Idempotency protection against duplicate recovery actions.
- Logging designed to avoid exposing sensitive TMS response bodies.

## 14. Workflow Objective

The overall objective is to reduce preventable Return-to-Origin (RTO) shipments by proactively contacting customers, understanding delivery issues, executing valid recovery actions, and synchronizing outcomes with the TMS.

The workflow combines AI-driven customer communication with deterministic business validation and controlled external system operations.
