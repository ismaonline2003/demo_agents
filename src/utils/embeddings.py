import os
from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()

_embedding_client: GoogleGenerativeAIEmbeddings | None = None


def get_embedding_client(
    model_name: str | None = None,
    api_key: str | None = None,
) -> GoogleGenerativeAIEmbeddings:
    """Returns a singleton instance of GoogleGenerativeAIEmbeddings.

    Defaults to the EMBEDDING_LLM_MODEL environment variable (or 'gemini-embedding-2')
    and GOOGLE_API_KEY.
    """
    global _embedding_client
    if _embedding_client is None:
        key = api_key or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise ValueError("GOOGLE_API_KEY environment variable is not set")
        model = model_name or os.getenv("EMBEDDING_LLM_MODEL", "gemini-embedding-2")
        _embedding_client = GoogleGenerativeAIEmbeddings(
            model=model,
            google_api_key=key,
        )
    return _embedding_client
