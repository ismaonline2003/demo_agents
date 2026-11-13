import os
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain.chat_models.base import init_chat_model
from agents.sales_agent.state import State
from agents.sales_agent.nodes.answer_validator.prompt import (
    system_prompt_template,
    evaluation_prompt_template,
)

load_dotenv()
LLM_MODEL = os.getenv("LLM_MODEL", "google_genai:gemini-3.8-flash")


class SupervisorValidation(BaseModel):
    send_response: bool = Field(
        description="True if the response is convincing, accurate, and ready to send to the customer; False if it requires regeneration"
    )
    feedback: str | None = Field(
        default=None,
        description="If send_response is False, provide a concise explanation of what is wrong or needs improvement. Otherwise None."
    )


llm = init_chat_model(
    model=LLM_MODEL,
    temperature=0
)
llm_validator = llm.with_structured_output(schema=SupervisorValidation)


def answer_validator(state: State):
    messages = state.get("messages", [])
    company_name = state.get("company_name", "") or "our store"
    current_retries = state.get("validation_retries", 0)

    if not messages:
        return {
            "send_response": True,
            "validator_feedback": None,
            "validation_retries": 0,
        }

    system_prompt = system_prompt_template.format(
        company_name=company_name
    )

    last_msg = messages[-1]
    candidate_text = getattr(last_msg, "text", None) or (last_msg.content if hasattr(last_msg, "content") else str(last_msg))
    if isinstance(candidate_text, list):
        candidate_text = " ".join(b.get("text", "") for b in candidate_text if isinstance(b, dict) and "text" in b)

    # Prior history excluding the last message (which is the candidate response)
    history = messages[:-1][-30:]

    evaluation_instruction = evaluation_prompt_template.format(
        candidate_response=candidate_text
    )

    validation_messages = [("system", system_prompt)] + history + [("user", evaluation_instruction)]
    result: SupervisorValidation = llm_validator.invoke(validation_messages)

    # If the response is convincing OR we reached the max retry limit of 3
    if result.send_response is True or (current_retries + 1 >= 3):
        return {
            "send_response": True,
            "validator_feedback": None,
            "validation_retries": 0,
        }

    # If rejected and still within retry limit
    return {
        "send_response": False,
        "validator_feedback": result.feedback or "Please review the customer request and previous tool outputs carefully.",
        "validation_retries": current_retries + 1,
    }
