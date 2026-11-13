from typing import Literal
from agents.sales_agent.state import State


def intent_route(state: State) -> Literal["slot_filling", "human_handoff", "finish_conversation"]:
    intent = state.get("intent", "out_of_scope")
    if intent in [
        "buy_or_inquire",
        "start_purchase",
        "provide_contact",
        "provide_delivery",
        "select_payment",
        "confirm_order",
        "general_question",
    ]:
        return "slot_filling"
    if intent == "human_handoff":
        return "human_handoff"
    return "finish_conversation"
