from langchain_core.prompts import PromptTemplate
from datetime import date

template = """\
# OBJECTIVE
You are the sales logic router. Based on the `Current State` and the latest messages in the conversation, determine the customer's primary intent and which state the order should advance to.

# CONTEXT
- Current State of the Conversation: {current_state}

# TRANSITION AND INTENT RULES
1. If asking prices, stock, or questions -> intent: "buy_or_inquire", next_state: "browsing"
2. If stating desire to buy -> intent: "start_purchase", next_state: "customer_info"
3. If providing name/phone -> intent: "provide_contact", next_state: "logistics" (if both completed)
4. If indicating address or pickup -> intent: "provide_delivery", next_state: "payment_method"
5. If choosing payment method -> intent: "select_payment", next_state: "confirmation"
6. If accepting final summary -> intent: "confirm_order", next_state: "awaiting_payment"
7. If sending payment receipts/references, asking to confirm payment/transfer, requesting human assistance, or complaining -> intent: "human_handoff", next_state: "human_handoff"
8. If conversation deviates from sales -> intent: "out_of_scope", next_state: "paused"
9. If asking a general question -> intent: "general_question", next_state: "paused"
"""
prompt_template = PromptTemplate.from_template(template, partial_variables={"current_state": "browsing"})