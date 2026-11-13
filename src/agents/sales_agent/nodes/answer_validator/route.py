from typing import Literal
from agents.sales_agent.state import State


def answer_validator_route(state: State) -> Literal["answer_generator", "__end__"]:
    """
    Conditional validator routing:
    - If send_response is True: message is approved, routing terminates at __end__.
    - If send_response is False: candidate response was not convincing, routes back to answer_generator.
    """
    if state.get("send_response") is True:
        return "__end__"
    return "answer_generator"

