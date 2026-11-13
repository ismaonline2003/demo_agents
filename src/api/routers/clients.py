from fastapi import APIRouter, HTTPException, status
from api.db import DbDep
from api.schemas import ClientCreate, ClientUpdate, ClientRead
from api.crud import (
    create_client,
    get_client,
    get_clients,
    update_client,
    delete_client,
)

router = APIRouter()

@router.post("/", response_model=ClientRead, status_code=status.HTTP_201_CREATED)
async def create_new_client(client_in: ClientCreate, db: DbDep):
    """Creates a new client."""
    return await create_client(db, client_in)


@router.get("/", response_model=list[ClientRead])
async def list_clients(db: DbDep, skip: int = 0, limit: int = 100):
    """Retrieves a paginated list of clients."""
    return await get_clients(db, skip=skip, limit=limit)


@router.get("/{client_id}", response_model=ClientRead)
async def read_client(client_id: str, db: DbDep):
    """Retrieves a client by their ID."""
    client = await get_client(db, client_id)
    if not client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client with id '{client_id}' not found",
        )
    return client


@router.put("/{client_id}", response_model=ClientRead)
async def modify_client(client_id: str, client_in: ClientUpdate, db: DbDep):
    """Updates an existing client's details."""
    client = await update_client(db, client_id, client_in)
    if not client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client with id '{client_id}' not found",
        )
    return client


@router.delete("/{client_id}", status_code=status.HTTP_200_OK)
async def remove_client(client_id: str, db: DbDep):
    """Deletes a client by their ID."""
    deleted = await delete_client(db, client_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client with id '{client_id}' not found",
        )
    return {"status": "success", "message": f"Client '{client_id}' deleted successfully"}
