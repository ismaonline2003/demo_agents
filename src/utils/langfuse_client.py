import os
import sys
from typing import Any
from dotenv import load_dotenv

load_dotenv()


def _ensure_langchain_compatibility() -> None:
    """Provides compatibility shims for Langfuse when running LangChain >= 1.0.

    Langfuse v2 expects `langchain.callbacks.base` and `langchain.schema.*`, which
    were moved to `langchain_core` and `langchain_classic` in LangChain 1.x.
    """
    if "langchain.callbacks" not in sys.modules:
        try:
            import langchain_classic.callbacks as classic_callbacks
            import langchain_classic.callbacks.base as classic_callbacks_base
            sys.modules["langchain.callbacks"] = classic_callbacks
            sys.modules["langchain.callbacks.base"] = classic_callbacks_base
        except ImportError:
            try:
                import langchain_core.callbacks as core_callbacks
                import langchain_core.callbacks.base as core_callbacks_base
                sys.modules["langchain.callbacks"] = core_callbacks
                sys.modules["langchain.callbacks.base"] = core_callbacks_base
            except ImportError:
                pass

    if "langchain.schema" not in sys.modules:
        try:
            import langchain_classic.schema as classic_schema
            import langchain_classic.schema.agent as classic_schema_agent
            import langchain_classic.schema.document as classic_schema_doc
            sys.modules["langchain.schema"] = classic_schema
            sys.modules["langchain.schema.agent"] = classic_schema_agent
            sys.modules["langchain.schema.document"] = classic_schema_doc
        except ImportError:
            pass


def is_langfuse_configured() -> bool:
    """Checks whether the necessary Langfuse environment variables are defined."""
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY")
    return bool(public_key and secret_key and not public_key.startswith("pk-lf-..."))


def get_langfuse_callback(
    session_id: str | None = None,
    user_id: str | None = None,
    tags: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
):
    """Instantiates and returns a Langfuse CallbackHandler if configured in environment.

    Returns None if Langfuse credentials are not provided or incomplete, ensuring
    graceful degradation without runtime errors.
    """
    if not is_langfuse_configured():
        return None

    try:
        _ensure_langchain_compatibility()
        from langfuse.callback import CallbackHandler

        public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
        secret_key = os.getenv("LANGFUSE_SECRET_KEY")
        host = (os.getenv("LANGFUSE_HOST") or os.getenv("LANGFUSE_BASEURL") or "http://localhost:3000").rstrip("/")

        default_tags = [t.strip() for t in os.getenv("LANGFUSE_DEFAULT_TAGS", "sales-agent").split(",") if t.strip()]
        resolved_tags = tags if tags is not None else default_tags

        handler = CallbackHandler(
            public_key=public_key,
            secret_key=secret_key,
            host=host,
            session_id=session_id,
            user_id=user_id,
            tags=resolved_tags,
            metadata=metadata or {},
        )
        return handler
    except Exception as e:
        print(f"Warning: Failed to initialize Langfuse CallbackHandler: {e}")
        return None


def flush_langfuse(handler: Any) -> None:
    """Flushes queued events from the Langfuse handler safely."""
    if handler and hasattr(handler, "flush"):
        try:
            handler.flush()
        except Exception as e:
            print(f"Warning: Error flushing Langfuse handler: {e}")
