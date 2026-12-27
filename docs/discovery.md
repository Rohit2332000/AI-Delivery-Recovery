# Dellivery – Discovery & Scope

## 1. Problem and Users

Dellivery manages delivery exceptions (NDR – Non-Delivery Reports) for shipments that fail their first delivery attempt.

The pilot focuses on reducing avoidable Return to Origin (RTO) shipments by contacting customers, understanding the reason for delivery failure, and coordinating an appropriate recovery action.

Primary users:
- Customers: receive delivery-related messages and request a reattempt, address correction, or other supported action.
- Operations team: monitor exceptions, review conversations, and take over cases requiring human assistance.
- Dellivery operations managers: track recovery performance and operational outcomes.

## 2. Current Process and Opportunity

The existing NDR process requires delivery exceptions to be reviewed and resolved through operational follow-up.

The pilot introduces an AI-assisted workflow:

1. Receive NDR events through TMS webhooks or polling.
2. Retrieve shipment and customer context from the TMS.
3. Contact the customer through a WhatsApp-style web chat.
4. Understand the failure reason and communicate in the customer's language.
5. Collect and validate the information required for a recovery action.
6. Confirm the action with the customer and write the outcome back to the TMS.
7. Record shipment events and expose conversations for operations monitoring.
8. Escalate cases requiring human intervention.

The pilot aims to reduce manual follow-up and recover shipments that might otherwise become RTO.

## 3. Success Metrics

The following metrics will be measured during the pilot. Baseline values must be established from historical TMS data rather than assumed.

| Metric | Definition |
|---|---|
| RTO rate | RTO shipments / total shipments |
| Reattempt success rate | Successfully delivered reattempts / completed reattempts |
| Contact rate | Customers successfully contacted / eligible NDR shipments |
| Resolution rate | NDR conversations reaching a confirmed outcome / conversations started |
| Rescue rate | Shipments successfully recovered / eligible NDR shipments |
| Time to resolve | Time between NDR creation and confirmed resolution |
| Cost per rescued shipment | Total pilot operating cost / rescued shipments |

Compare pilot performance against the historical baseline and report results by failure reason, language, and brand where data permits.

## 4. Scope

### In scope
- TMS NDR ingestion through webhooks and polling.
- Resilient TMS API integration with retries, backoff, rate limiting, pagination, and idempotent writes.
- Multilingual AI-assisted customer conversations.
- Rescheduling delivery attempts.
- Address correction with pincode serviceability validation and landmark collection.
- Prepaid conversion where supported by the TMS.
- Customer refusal and STOP opt-out handling.
- Human handover and operator monitoring.
- TMS outcome write-back and shipment event timeline.
- Operational metrics and evaluation of sample conversations.

### Out of scope
- Replacing the TMS or delivery management platform.
- Guaranteeing successful delivery or preventing every RTO.
- Promising refunds, discounts, or compensation.
- Automatically approving unsupported customer requests.
- Full production-scale outbound calling during the initial pilot.

## 5. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| TMS rate limits and intermittent failures | Retry with exponential backoff for safe reads, rate limiting, and controlled write handling |
| Duplicate write-backs | Idempotency keys and reconciliation after uncertain write responses |
| Incorrect AI interpretation | Structured validation, explicit customer confirmation, and human escalation |
| Unsupported pincode or address | Validate serviceability before updating the TMS |
| Language and translation errors | Test English, Hindi, Hinglish, and Tamil conversations |
| Customer privacy exposure | Mask PII in LLM prompts and application logs |
| Abusive or irrelevant messages | Politely close or escalate according to conversation policy |
| Unresponsive customers | Limit follow-up to one reminder in the pilot |

## 6. Pilot Approach

Start with the supplied NDR events and sample conversations. Validate the end-to-end workflow, TMS write-back reliability, customer outcomes, and operator experience before expanding deployment.

Review RTO rate, reattempt success, rescue rate, resolution time, and operating cost during the pilot.
