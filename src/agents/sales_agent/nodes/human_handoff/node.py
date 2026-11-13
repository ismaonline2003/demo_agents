import os
from dotenv import load_dotenv
from langchain.chat_models.base import init_chat_model
from langchain_core.messages import AIMessage
from agents.sales_agent.state import State
from agents.sales_agent.nodes.human_handoff.prompt import prompt_template

load_dotenv()
LLM_MODEL = os.getenv("LLM_MODEL", "google_genai:gemini-3.8-flash")

llm = init_chat_model(
    model=LLM_MODEL,
    temperature=0
)


def human_handoff(state: State):
    messages = state.get("messages", [])
    company_name = state.get("company_name", "") or "our store"

    system_prompt = prompt_template.format(company_name=company_name)
    history = messages[-10:]

    llm_call = llm.invoke([("system", system_prompt)] + history)

    response_text = getattr(llm_call, "text", None) or (
        llm_call.content if hasattr(llm_call, "content") else str(llm_call)
    )
    if isinstance(response_text, list):
        response_text = " ".join(
            b.get("text", "") for b in response_text if isinstance(b, dict) and "text" in b
        )

    return {
        "messages": [AIMessage(content=response_text)],
        "state": "human_handoff",
    }
