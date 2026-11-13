from fastapi import APIRouter, HTTPException, status
from api.db import DbDep
from api.auth import AdminUserDep
from api.schemas import (
    DeliveryMethodCreate,
    DeliveryMethodUpdate,
    DeliveryMethodRead,
    DeliveryMethodEmbedRequest,
    DeliveryMethodEmbedResponse,
)
from api.crud import (
    create_delivery_method,
    get_delivery_method,
    get_delivery_methods,
    update_delivery_method,
    delete_delivery_method,
    seed_delivery_methods,
    embed_delivery_methods,
)

router = APIRouter()


@router.post("/", response_model=DeliveryMethodRead, status_code=status.HTTP_201_CREATED)
async def create_new_delivery_method(
    delivery_in: DeliveryMethodCreate, db: DbDep, admin: AdminUserDep
):
    """Creates a new delivery method. Requires Admin role."""
    return await create_delivery_method(db, delivery_in)


@router.post("/seed", status_code=status.HTTP_201_CREATED)
async def seed_delivery_methods_endpoint(db: DbDep, admin: AdminUserDep):
    """Seeds the catalog with standard delivery methods (Pickup, Caracas Delivery, Shipping via ZOOM/MRW). Requires Admin role."""
    return await seed_delivery_methods(db)


@router.post("/embed", response_model=DeliveryMethodEmbedResponse, status_code=status.HTTP_200_OK)
async def embed_delivery_methods_endpoint(
    db: DbDep,
    admin: AdminUserDep,
    payload: DeliveryMethodEmbedRequest | None = None,
):
    """Generates gemini-embedding-2 vectors for delivery methods. Requires Admin role.

    - Send `{"delivery_method_id": "<uuid>"}` to embed a specific delivery method.
    - Send `{}` or omit body to embed all delivery methods that do not have vectors yet.
    - Set `"force": true` to regenerate vectors even if already present.
    """
    delivery_method_id = payload.delivery_method_id if payload else None
    force = payload.force if payload else False
    try:
        return await embed_delivery_methods(db, delivery_method_id=delivery_method_id, force=force)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate embeddings: {str(e)}",
        )


@router.get("/", response_model=list[DeliveryMethodRead])
async def list_delivery_methods(db: DbDep, skip: int = 0, limit: int = 100):
    """Retrieves a paginated list of delivery methods."""
    return await get_delivery_methods(db, skip=skip, limit=limit)


@router.get("/{delivery_id}", response_model=DeliveryMethodRead)
async def read_delivery_method(delivery_id: str, db: DbDep):
    """Retrieves a delivery method by its ID."""
    delivery = await get_delivery_method(db, delivery_id)
    if not delivery:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Delivery method with id '{delivery_id}' not found",
        )
    return delivery


@router.put("/{delivery_id}", response_model=DeliveryMethodRead)
async def modify_delivery_method(
    delivery_id: str, delivery_in: DeliveryMethodUpdate, db: DbDep, admin: AdminUserDep
):
    """Updates an existing delivery method. Requires Admin role."""
    delivery = await get_delivery_method(db, delivery_id)
    if not delivery:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Delivery method with id '{delivery_id}' not found",
        )
    return await update_delivery_method(db, delivery, delivery_in)


@router.delete("/{delivery_id}", status_code=status.HTTP_200_OK)
async def remove_delivery_method(delivery_id: str, db: DbDep, admin: AdminUserDep):
    """Deletes a delivery method by its ID. Requires Admin role."""
    delivery = await get_delivery_method(db, delivery_id)
    if not delivery:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Delivery method with id '{delivery_id}' not found",
        )
    await delete_delivery_method(db, delivery)
    return {
        "status": "success",
        "message": f"Delivery method '{delivery_id}' deleted successfully",
    }

