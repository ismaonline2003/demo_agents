from pydantic import BaseModel, Field, ConfigDict


class KnowledgeChunkRead(BaseModel):
    id: str
    knowledge_id: str
    chunk_index: int
    content: str
    has_embedding: bool = False
    model_config = ConfigDict(from_attributes=True)


class KnowledgeBase(BaseModel):
    name: str


class KnowledgeRead(KnowledgeBase):
    id: str
    file_path: str
    create_date: str
    has_embedding: bool = False
    total_chunks: int = 0
    model_config = ConfigDict(from_attributes=True)


class KnowledgeDetailRead(KnowledgeRead):
    chunks: list[KnowledgeChunkRead] = Field(default_factory=list)


class KnowledgeUpdate(BaseModel):
    name: str | None = None


class KnowledgeEmbedRequest(BaseModel):
    knowledge_id: str | None = None
    force: bool = False


class KnowledgeEmbedResponse(BaseModel):
    total_documents_processed: int
    total_chunks_processed: int
    message: str
    updated_knowledge_ids: list[str] = Field(default_factory=list)
