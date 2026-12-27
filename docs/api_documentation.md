
# API Documentation

## 1. Overview

The Dellivery AI Delivery Recovery Agent exposes REST APIs through FastAPI.

**Application:** Dellivery AI Delivery Recovery Agent  
**Version:** 1.0.0  
**Base API path:** `/api`  
**API documentation UI:** `/docs`  
**Alternative API documentation:** `/redoc`

The API supports NDR ingestion, customer conversations, shipment tracking, recovery analytics, and operations dashboard functionality.

## 2. Health Check

### GET `/health`

Checks whether the application is running.

**Response:**
```json
{
  "status": "healthy",
  "service": "dellivery-recovery-agent"
}
```

## 3. Webhook APIs

### POST `/api/webhooks/ndr`

Receives an NDR event from the TMS.

**Request body:**
```json
{
  "event": "ndr.created",
  "data": {
    "awb": "DLVSD2FF8420"
  }
}
```

The `data` object must contain the fields required by the NDR ingestion service.

**Processing:**
1. Validates the event type.
2. Ingests the NDR event.
3. Creates the associated shipment, customer, conversation, and event records as applicable.
4. Sends an initial customer notification when a new NDR is created.
5. Returns the processing and notification results.

**Responses:**
- `200` — Event processed.
- `400` — Unsupported webhook event.
- `422` — Invalid NDR event data.

## 4. Conversation APIs

Base path: `/api/conversations`

### 4.1 Customer Chat Access

**POST `/api/conversations/customer/access`**

Authenticates a customer using their AWB and registered phone number.

**Request body:**
```json
{
  "awb": "DLVSD2FF8420",
  "phone": "9876543210"
}
```

Returns a customer chat access token and conversation information.

### 4.2 List Conversations

**GET `/api/conversations/`**

Retrieves conversations with pagination and an optional status filter.

**Query parameters:**
- `status` — Optional status filter.
- `page` — Page number; default `1`.
- `page_size` — Records per page; default `20`, maximum `100`.

### 4.3 Take Over a Conversation

**POST `/api/conversations/{conversation_id}/takeover`**

Pauses AI handling and transfers the conversation to human operations.

### 4.4 Resume AI Handling

**POST `/api/conversations/{conversation_id}/resume`**

Resumes AI handling for an eligible conversation.

### 4.5 Get Conversation Details

**GET `/api/conversations/{conversation_id}`**

Retrieves conversation details, customer information, shipment information, NDR information, assigned operator, and recovery actions.

Customer phone numbers are masked in the response.

### 4.6 Get Conversation Messages

**GET `/api/conversations/{conversation_id}/messages`**

Retrieves paginated conversation history.

**Query parameters:**
- `page` — Default `1`.
- `page_size` — Default `50`, maximum `100`.

### 4.7 Get Customer Chat Messages

**GET `/api/conversations/customer-chat/{conversation_id}/messages`**

Retrieves conversation history using customer chat authentication.

### 4.8 Send Customer Message

**POST `/api/conversations/{conversation_id}/messages`**

Processes a customer message through the conversation and recovery agent.

**Request body:**
```json
{
  "message": "Please deliver my order tomorrow evening."
}
```

### 4.9 Send Authenticated Customer Chat Message

**POST `/api/conversations/customer-chat/{conversation_id}/messages`**

Processes a customer message using the authenticated customer chat session.

**Request body:**
```json
{
  "message": "Please deliver my order tomorrow evening."
}
```

### 4.10 Send Operator Message

**POST `/api/conversations/{conversation_id}/operator-messages`**

Allows an operator to respond to a conversation that has been handed over to human operations.

**Request body:**
```json
{
  "message": "Our delivery team will contact you shortly."
}
```

### Conversation Authentication

Customer chat endpoints use a bearer JWT access token obtained through the customer access endpoint.

The customer token is validated against the conversation and shipment associated with that session.

## 5. Analytics APIs

Base path: `/api/analytics`

### GET `/api/analytics/dashboard`

Returns dashboard analytics for a selected date range.

**Query parameters:**
- `start_date` — Optional start date (`YYYY-MM-DD`).
- `end_date` — Optional end date (`YYYY-MM-DD`).

**Response model:** `DashboardAnalyticsResponse`

**Errors:**
- `400` — Invalid date range or analytics validation error.

## 6. Dashboard APIs

Base path: `/api/dashboard`

### GET `/api/dashboard/summary`

Returns summary metrics for the operations dashboard.

**Query parameters:**
- `start_date` — Optional start date.
- `end_date` — Optional end date.

**Response model:** `DashboardAnalyticsResponse`

**Errors:**
- `400` — Invalid date range or analytics validation error.

## 7. Shipment APIs

Base path: `/api/shipments`

### 7.1 List Shipments

**GET `/api/shipments/`**

Returns a paginated list of shipments.

**Query parameters:**
- `page` — Default `1`, minimum `1`.
- `page_size` — Default `50`, maximum `100`.
- `status` — Optional shipment status filter.
- `payment_mode` — Optional payment mode filter.

### 7.2 Get Shipment Timeline

**GET `/api/shipments/{awb}/timeline`**

Returns chronological events associated with a shipment.

The response includes:
- Shipment ID
- AWB
- Total event count
- Event ID and type
- Event title and description
- Event source and details
- Event creation timestamp

**Errors:**
- `404` — Shipment not found.

### 7.3 Get Shipment by ID

**GET `/api/shipments/id/{shipment_id}`**

Retrieves shipment information using its UUID.

**Errors:**
- `404` — Shipment not found.

### 7.4 Get Shipment by AWB

**GET `/api/shipments/{awb}`**

Retrieves shipment information using its Air Waybill number.

**Errors:**
- `404` — Shipment not found.

## 8. Background Processing

The application runs an automatic NDR polling task during startup.

**Polling configuration:**
- Polling interval: 60 seconds.
- NDR status: `open`.
- Page size: 50 records.

The polling service retrieves open NDR events from the TMS and passes them to the ingestion service.

The polling process tracks:
- Total events fetched.
- Newly created NDR records.
- Duplicate events.
- Failed events.
- Pages processed.
- Processing duration.

The background task is cancelled gracefully during application shutdown.

## 9. Error Handling

The API uses standard HTTP status codes.

| Status code | Description |
|---|---|
| 200 | Request processed successfully |
| 400 | Invalid request or parameters |
| 401 | Authentication required or invalid credentials |
| 404 | Requested resource not found |
| 422 | Request validation or invalid event data error |
| 500 | Unexpected server-side error |

Actual error responses depend on the endpoint and its underlying service.

## 10. Interactive API Testing

FastAPI Swagger UI:

`http://localhost:8000/docs`

ReDoc:

`http://localhost:8000/redoc`

These interfaces can be used to inspect registered endpoints, request schemas, response models, and test API operations.
