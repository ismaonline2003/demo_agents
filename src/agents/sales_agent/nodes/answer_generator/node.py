import json
import os
from dotenv import load_dotenv
from langchain.chat_models.base import init_chat_model
from langchain_core.messages import AIMessage
from agents.sales_agent.state import State
from agents.sales_agent.nodes.answer_generator.prompt import prompt_template

load_dotenv()
LLM_MODEL = os.getenv("LLM_MODEL", "google_genai:gemini-3.8-flash")

llm = init_chat_model(
    model=LLM_MODEL,
    temperature=0
)


def answer_generator(state: State):
    history = state.get("messages", [])
    company_name = state.get("company_name", "") or "our store"
    order_state = state.get("state", "browsing")
    next_step = state.get("next_step") or "Assist the customer and guide them forward"
    validator_feedback = state.get("validator_feedback")

    # Format the current sale order as concise readable context
    sale_order = state.get("sale_order")
    if sale_order and sale_order.get("lines"):
        lines_desc = []
        for l in sale_order.get("lines", []):
            prod_name = (l.get("product") or {}).get("name", "Product")
            lines_desc.append(
                f"- {l.get('quantity', 1)}x {prod_name} | Unit: ${l.get('price_unit', 0)} | Total: ${l.get('line_total_usd', 0)}"
            )
        lines_str = "\n".join(lines_desc)
        total_usd = sale_order.get("order_amount_with_taxes_usd", 0)
        total_bs = sale_order.get("order_amount_with_taxes_bs", 0)
        sale_order_summary = (
            f"Items in Order:\n{lines_str}\n"
            f"Order Status: {sale_order.get('state', 'draft')}\n"
            f"Total Amount: ${total_usd:.2f} USD (approx. {total_bs:.2f} Bs)"
        )
    else:
        sale_order_summary = "No products confirmed or added to the order yet."

    # If the supervisor requested reformulation, guide the model and omit the rejected draft from context
    if validator_feedback and history:
        reformulation_instructions = (
            f"IMPORTANT - REFORMULATION REQUIRED:\n"
            f"Your previous response draft was rejected by the supervisor with the following feedback:\n"
            f"\"{validator_feedback}\"\n"
            f"Carefully correct these mistakes, verify all tool data/facts, and generate an improved response."
        )
        last_messages = history[:-1][-30:]
    else:
        reformulation_instructions = "Draft your response naturally following the conversation flow."
        last_messages = history[-30:]

    # Extract any recent tool outputs so the answer generator can quote exact specs/prices
    tool_results = []
    clean_history = []
    for msg in last_messages:
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            continue
        if type(msg).__name__ == "ToolMessage":
            tool_results.append(str(msg.content))
            continue
        if isinstance(msg, AIMessage) and not msg.content:
            continue
        clean_history.append(msg)

    tools_context = "\n".join(tool_results) if tool_results else "No specific tool output in this turn."

    SYSTEM_PROMPT = prompt_template.format(
        company_name=company_name,
        order_state=order_state,
        next_step=next_step,
        sale_order_summary=sale_order_summary,
        reformulation_instructions=reformulation_instructions,
    )
    if tool_results:
        SYSTEM_PROMPT += f"\n\nAdditional Verified Information from Database/Tools:\n{tools_context}"

    # Prepare message history for Gemini:
    # Google GenAI requires conversation to alternate properly and NOT end with an AIMessage turn.
    call_messages = [("system", SYSTEM_PROMPT)] + list(clean_history)
    if clean_history and isinstance(clean_history[-1], AIMessage):
        call_messages = [("system", SYSTEM_PROMPT)] + list(clean_history[:-1])

    llm_call = llm.invoke(call_messages)

    response_text = getattr(llm_call, "text", None) or (
        llm_call.content if hasattr(llm_call, "content") else str(llm_call)
    )
    if isinstance(response_text, list):
        response_text = " ".join(
            b.get("text", "") for b in response_text if isinstance(b, dict) and "text" in b
        )

    return {"messages": [AIMessage(content=response_text)]}