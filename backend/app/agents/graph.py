
import logging

from langgraph.graph import StateGraph, START, END

from app.agents.state import DeliveryAgentState
from app.agents.nodes.detect_intent import detect_intent
from app.agents.nodes.collect_information import collect_information
from app.agents.nodes.validate_request import validate_request
from app.agents.nodes.human_handover import human_handover
from app.agents.nodes.execute_recovery import execute_recovery
from app.agents.response_generator import ResponseGenerator

logger = logging.getLogger(__name__)


async def generate_response(state: DeliveryAgentState) -> dict:
    """Generate the final customer-facing response."""
    generator = ResponseGenerator()
    response = await generator.generate(state)
    return {"assistant_response": response}


def prepare_confirmation(state: DeliveryAgentState) -> dict:
    """Store reschedule details while waiting for customer confirmation."""
    return {
        "confirmation_pending": True,
        "pending_intent": "reschedule",
        "pending_requested_date": state.get("requested_date"),
        "pending_requested_slot": state.get("requested_slot"),
    }

def route_after_intent(state: DeliveryAgentState) -> str:
    intent = state.get("intent", "other")

    if intent == "opt_out":
        return "execute_recovery"

    if (
        state.get("requires_human")
        or intent in {"abuse", "order_not_recognized"}
        or state.get("error")
    ):
        return "human_handover"

    return "collect_information"


def route_after_collection(state: DeliveryAgentState) -> str:
    missing = state.get("missing_information", [])

    if missing:
        return "generate_response"

    return "validate_request"


def route_after_validation(state: DeliveryAgentState) -> str:
    if not state.get("is_valid", False):
        return "generate_response"

    # A reschedule must be explicitly confirmed before TMS execution.
    if (
        state.get("intent") == "reschedule"
        and not state.get("customer_confirmed", False)
    ):
        return "prepare_confirmation"

    return "execute_recovery"



def route_after_recovery(state: DeliveryAgentState) -> str:
    # Never generate another customer-facing message after opt-out.
    if state.get("intent") == "opt_out":
        return END

    return "generate_response"


def build_graph():
    workflow = StateGraph(DeliveryAgentState)

    workflow.add_node("detect_intent", detect_intent)
    workflow.add_node("collect_information", collect_information)
    workflow.add_node("validate_request", validate_request)
    workflow.add_node("prepare_confirmation", prepare_confirmation)
    workflow.add_node("execute_recovery", execute_recovery)
    workflow.add_node("human_handover", human_handover)
    workflow.add_node("generate_response", generate_response)

    workflow.add_edge(START, "detect_intent")

    workflow.add_conditional_edges(
        "detect_intent",
        route_after_intent,
        {
            "execute_recovery": "execute_recovery",
            "human_handover": "human_handover",
            "collect_information": "collect_information",
        },
    )

    workflow.add_conditional_edges(
        "collect_information",
        route_after_collection,
        {
            "generate_response": "generate_response",
            "validate_request": "validate_request",
        },
    )

    workflow.add_conditional_edges(
        "validate_request",
        route_after_validation,
        {
            "generate_response": "generate_response",
            "prepare_confirmation": "prepare_confirmation",
            "execute_recovery": "execute_recovery",
        },
    )
    workflow.add_edge("prepare_confirmation", "generate_response")

    workflow.add_conditional_edges(
        "execute_recovery",
        route_after_recovery,
        {
            END: END,
            "generate_response": "generate_response",
        },
    )

    workflow.add_edge("human_handover", END)
    workflow.add_edge("generate_response", END)

    return workflow.compile()


delivery_recovery_graph = build_graph()
