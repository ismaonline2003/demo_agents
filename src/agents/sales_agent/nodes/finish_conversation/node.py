import os
from dotenv import load_dotenv
from langchain.chat_models.base import init_chat_model
from langchain_core.messages import AIMessage
from agents.sales_agent.state import State
from agents.sales_agent.nodes.classification.prompt import template

load_dotenv()
LLM_MODEL = os.getenv("LLM_MODEL", "google_genai:gemini-3.8-flash")

google_api_key = os.getenv("GOOGLE_API_KEY", "")
llm = init_chat_model(
    model=LLM_MODEL,
    temperature=0
)


def finish_conversation(state: State):
    new_state: State = {}
    history = state["messages"]
    last_messages = history[-10:]
    company_name = state.get("company_name", "")

    SYSTEM_PROMPT = template.format(company_name=company_name)
    llm_call = llm.invoke([("system", SYSTEM_PROMPT)] + last_messages)

    new_state["messages"] = [AIMessage(content=llm_call.text)]
    
    return new_state