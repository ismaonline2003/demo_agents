import os
from dotenv import load_dotenv
from typing import Literal
from pydantic import BaseModel, Field
from langchain.chat_models.base import init_chat_model
from agents.sales_agent.state import State
from agents.sales_agent.nodes.classification.prompt import template

load_dotenv()
LLM_MODEL = os.getenv("LLM_MODEL", "google_genai:gemini-3.8-flash")

class ClassificationInfo(BaseModel):
    intent: Literal["buy_or_inquire", "start_purchase", "provide_contact", "provide_delivery", "select_payment", "confirm_order", "human_handoff", "out_of_scope", "general_question"] = Field(description="The intent of the contact")
    state: Literal["browsing", "customer_info", "logistics", "payment_method", "confirmation", "awaiting_payment", "completed", "cancelled", "human_handoff"] = Field(description="The sale order state of the conversation")

google_api_key = os.getenv("GOOGLE_API_KEY", "")
llm = init_chat_model(
    model=LLM_MODEL,
    temperature=0
)
llm_with_structured_output = llm.with_structured_output(schema=ClassificationInfo)


def classification(state: State):
    new_state: State = {}
    history = state.get("messages", [])
    if not history:
        return new_state

    state = state.get("state", "")
    last_message = history[-1]
    
    SYSTEM_PROMPT = template.format(current_state=state)
    user_content = (
        getattr(last_message, "text", None)
        or (last_message.content if hasattr(last_message, "content") else str(last_message))
    )
    if isinstance(user_content, list):
        user_content = " ".join(
            block.get("text", "") for block in user_content if isinstance(block, dict) and "text" in block
        )
    llm_call = llm_with_structured_output.invoke([
        ("system", SYSTEM_PROMPT), 
        ("user", user_content)
    ])
    new_state["intent"] = llm_call.intent
    return new_state
