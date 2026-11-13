import os
from dotenv import load_dotenv
load_dotenv()
from pydantic import BaseModel
from fastapi import FastAPI
from agents.sales_agent.agent import make_graph
from langchain_core.messages import HumanMessage
from fastapi.responses import StreamingResponse
from api.db import lifespan, CheckpointerDep, DbDep
from api.crud import upsert_sale_order
from agents.sales_agent.nodes.sale_order_generator.schemas import SaleOrderGeneratorData
from utils.langfuse_client import get_langfuse_callback, flush_langfuse

from api.routers.clients import router as clients_router
from api.routers.products import router as products_router
from api.routers.orders import router as orders_router
from api.routers.payment_methods import router as payment_methods_router
from api.routers.delivery_methods import router as delivery_methods_router
from api.routers.currency_rates import router as currency_rates_router
from api.routers.auth import router as auth_router
from api.routers.knowledge import router as knowledge_router

class Message(BaseModel):
    message: str

app = FastAPI(
    title="Sales Agent API",
    description="API for managing clients, products, sales orders, payment methods, delivery methods, currency rates, authentication, and LangGraph chat",
    version="1.0.0",
    lifespan=lifespan,
)

# Include Authentication router
app.include_router(auth_router, prefix="/auth", tags=["Authentication"])

# Include CRUD routers
app.include_router(clients_router, prefix="/clients", tags=["Clients"])
app.include_router(products_router, prefix="/products", tags=["Products"])
app.include_router(orders_router, prefix="/orders", tags=["Sale Orders"])
app.include_router(payment_methods_router, prefix="/payment-methods", tags=["Payment Methods"])
app.include_router(delivery_methods_router, prefix="/delivery-methods", tags=["Delivery Methods"])
app.include_router(currency_rates_router, prefix="/currency-rates", tags=["Currency Rates"])
app.include_router(knowledge_router, prefix="/knowledge", tags=["Knowledge"])



@app.get("/")
def read_root():
    return {"message": "Sales Agent API running"}

@app.post("/chat/{chat_id}", tags=["Chat Agent"])
async def chat(chat_id: str, item: Message, checkpointer: CheckpointerDep, db: DbDep):
    # Langfuse observability callback (if configured)
    langfuse_handler = get_langfuse_callback(
        session_id=chat_id,
        metadata={"chat_id": chat_id},
    )
    callbacks = [langfuse_handler] if langfuse_handler else []

    # Thread configuration for checkpointer and callbacks
    config = {
        "configurable": {
            "thread_id": chat_id,
        },
        "callbacks": callbacks,
        "run_name": os.getenv("LANGFUSE_RUN_NAME", "sales_agent"),
    }
    human_message = HumanMessage(content=item.message)
    agent = make_graph(config={"checkpointer": checkpointer})
    state = {"messages": [human_message]}
    response = agent.invoke(state, config)

    # Safely flush events to Langfuse
    flush_langfuse(langfuse_handler)

    return response["messages"]