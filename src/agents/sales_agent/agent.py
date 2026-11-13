from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from typing import Any
from agents.sales_agent.state import State
from agents.sales_agent.nodes.classification.node import classification
from agents.sales_agent.nodes.slot_filling.node import slot_filling, tools
from agents.sales_agent.nodes.finish_conversation.node import finish_conversation
from agents.sales_agent.nodes.human_handoff.node import human_handoff
from agents.sales_agent.nodes.answer_generator.node import answer_generator
from agents.sales_agent.nodes.answer_validator.node import answer_validator
from agents.sales_agent.nodes.answer_validator.route import answer_validator_route
from agents.sales_agent.nodes.sale_order_generator.node import sale_order_generator
from agents.sales_agent.routes.intent.route import intent_route


def make_graph(config: dict[str, Any] | None = None):
    config = config or {}
    checkpointer = config.get("checkpointer", None)
    builder = StateGraph(State)
    builder.add_node("classification", classification)
    builder.add_node("finish_conversation", finish_conversation)
    builder.add_node("human_handoff", human_handoff)
    builder.add_node("slot_filling", slot_filling)
    builder.add_node("answer_generator", answer_generator)
    builder.add_node("tools", ToolNode(tools))
    builder.add_node("answer_validator", answer_validator)
    builder.add_node("sale_order_generator", sale_order_generator)

    builder.add_edge(START, 'classification')
    builder.add_conditional_edges('classification', intent_route)

    # slot_filling evaluates slots and calls tools if data is needed
    builder.add_conditional_edges(
        'slot_filling',
        tools_condition,
        {
            "tools": "tools",
            "__end__": "sale_order_generator",
        }
    )
    # tools results flow directly into sale_order_generator to construct/update the order
    builder.add_edge('tools', 'sale_order_generator')

    # sale_order_generator updates the order, then answer_generator crafts the response
    builder.add_edge('sale_order_generator', 'answer_generator')

    # answer_generator produces candidate response for answer_validator
    builder.add_edge('answer_generator', 'answer_validator')

    # Validation: if send_response=True finishes to END, if send_response=False returns to answer_generator
    builder.add_conditional_edges(
        'answer_validator',
        answer_validator_route,
        {
            "answer_generator": "answer_generator",
            "__end__": END,
        }
    )

    builder.add_edge('finish_conversation', END)
    builder.add_edge('human_handoff', END)

    return builder.compile(checkpointer=checkpointer)

agent = make_graph({})