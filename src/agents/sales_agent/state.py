from typing import Literal
from pydantic import BaseModel, Field
from langgraph.graph.message import MessagesState

class State(MessagesState):
    company_name: str
    customer_name: str
    customer_phone: str
    customer_id_number: str
    customer_address: str
    customer_payment_method: str
    customer_delivery_method: str
    intent: str
    sale_order: dict | None = Field(description="The sale order data of the conversation")
    state: Literal["browsing", "customer_info", "logistics", "payment_method", "confirmation", "awaiting_payment", "completed", "cancelled", "human_handoff"] = Field(description="The sale order state of the conversation")
    next_step: str
    send_response: bool | None
    validator_feedback: str | None
    validation_retries: int
