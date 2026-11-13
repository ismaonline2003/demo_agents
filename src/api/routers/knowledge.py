from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from api.db import DbDep
from api.auth import AdminUserDep
from api.schemas import (
    KnowledgeRead,
    KnowledgeDetailRead,
    KnowledgeEmbedRequest,
    KnowledgeEmbedResponse,
)
from api.crud import (
    get_knowledge,
    get_all_knowledge,
    save_uploaded_file,
    create_knowledge,
    update_knowledge,
    delete_knowledge,
    embed_knowledge,
)

router = APIRouter()


@router.get("/", response_model=list[KnowledgeRead])
async def list_knowledge_documents(db: DbDep, skip: int = 0, limit: int = 100):
    """Retrieves all knowledge documents registered in the system."""
    docs = await get_all_knowledge(db, skip=skip, limit=limit)
    return [
        KnowledgeRead(
            id=d.id,
            name=d.name,
            file_path=d.file_path,
            create_date=d.create_date,
            has_embedding=d.gemini_embedding_2_vector is not None,
            total_chunks=len(d.chunks),
        )
        for d in docs
    ]


@router.get("/{knowledge_id}", response_model=KnowledgeDetailRead)
async def read_knowledge_document(knowledge_id: str, db: DbDep):
    """Retrieves a specific knowledge document and its chunks."""
    doc = await get_knowledge(db, knowledge_id, include_chunks=True)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge document with id '{knowledge_id}' not found",
        )

    return KnowledgeDetailRead(
        id=doc.id,
        name=doc.name,
        file_path=doc.file_path,
        create_date=doc.create_date,
        has_embedding=doc.gemini_embedding_2_vector is not None,
        total_chunks=len(doc.chunks),
        chunks=[
            {
                "id": c.id,
                "knowledge_id": c.knowledge_id,
                "chunk_index": c.chunk_index,
                "content": c.content,
                "has_embedding": c.gemini_embedding_2_vector is not None,
            }
            for c in doc.chunks
        ],
    )


@router.post("/", response_model=KnowledgeRead, status_code=status.HTTP_201_CREATED)
async def upload_knowledge_document(
    db: DbDep,
    admin: AdminUserDep,
    name: str = Form(..., description="Descriptive name of the knowledge document"),
    file: UploadFile = File(..., description="Document file (.pdf, .md, .txt)"),
):
    """Uploads a new document (.pdf, .md, .txt) and stores it on server disk. Requires Admin role."""
    try:
        content_bytes = await file.read()
        saved_file_path = await save_uploaded_file(file.filename or "document.txt", content_bytes)
        new_doc = await create_knowledge(db, name=name, file_path=saved_file_path)

        return KnowledgeRead(
            id=new_doc.id,
            name=new_doc.name,
            file_path=new_doc.file_path,
            create_date=new_doc.create_date,
            has_embedding=False,
            total_chunks=0,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload document: {str(e)}",
        )


@router.put("/{knowledge_id}", response_model=KnowledgeRead)
async def modify_knowledge_document(
    knowledge_id: str,
    db: DbDep,
    admin: AdminUserDep,
    name: str | None = Form(None, description="Optional updated name"),
    file: UploadFile | None = File(None, description="Optional replacement document file"),
):
    """Updates a knowledge document name and/or replaces the physical file. Requires Admin role."""
    doc = await get_knowledge(db, knowledge_id, include_chunks=True)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge document with id '{knowledge_id}' not found",
        )

    try:
        new_path = None
        if file is not None and file.filename:
            content_bytes = await file.read()
            new_path = await save_uploaded_file(file.filename, content_bytes)

        updated_doc = await update_knowledge(
            db=db,
            knowledge=doc,
            name=name,
            new_file_path=new_path,
        )

        return KnowledgeRead(
            id=updated_doc.id,
            name=updated_doc.name,
            file_path=updated_doc.file_path,
            create_date=updated_doc.create_date,
            has_embedding=updated_doc.gemini_embedding_2_vector is not None,
            total_chunks=len(updated_doc.chunks),
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update document: {str(e)}",
        )


@router.delete("/{knowledge_id}", status_code=status.HTTP_200_OK)
async def remove_knowledge_document(knowledge_id: str, db: DbDep, admin: AdminUserDep):
    """Deletes a knowledge document and its file on disk. Requires Admin role."""
    doc = await get_knowledge(db, knowledge_id, include_chunks=True)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge document with id '{knowledge_id}' not found",
        )

    await delete_knowledge(db, doc)
    return {
        "status": "success",
        "message": f"Knowledge document '{knowledge_id}' and associated file deleted successfully",
    }


@router.post("/embed", response_model=KnowledgeEmbedResponse, status_code=status.HTTP_200_OK)
async def embed_knowledge_documents_endpoint(
    db: DbDep,
    admin: AdminUserDep,
    payload: KnowledgeEmbedRequest | None = None,
):
    """Generates gemini-embedding-2 vectors for knowledge documents and chunks. Requires Admin role.

    - Send `{"knowledge_id": "<uuid>"}` to process a specific document.
    - Send `{}` or omit body to embed all documents that haven't been processed yet.
    - Set `"force": true` to re-split and re-embed existing documents.
    """
    knowledge_id = payload.knowledge_id if payload else None
    force = payload.force if payload else False

    try:
        return await embed_knowledge(db, knowledge_id=knowledge_id, force=force)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate embeddings: {str(e)}",
        )
