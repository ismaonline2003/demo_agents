from fastapi import APIRouter, HTTPException, status
from api.db import DbDep
from api.auth import AdminUserDep
from api.schemas import (
    PaymentMethodCreate,
    PaymentMethodUpdate,
    PaymentMethodRead,
    PaymentMethodEmbedRequest,
    PaymentMethodEmbedResponse,
)
from api.crud import (
    create_payment_method,
    get_payment_method,
    get_payment_methods,
    update_payment_method,
    delete_payment_method,
    seed_payment_methods,
    embed_payment_methods,
)

router = APIRouter()


@router.post("/", response_model=PaymentMethodRead, status_code=status.HTTP_201_CREATED)
async def create_new_payment_method(
    pm_in: PaymentMethodCreate, db: DbDep, admin: AdminUserDep
):
    """Creates a new payment method. Requires Admin role."""
    return await create_payment_method(db, pm_in)


@router.post("/seed", status_code=status.HTTP_201_CREATED)
async def seed_payment_methods_endpoint(db: DbDep, admin: AdminUserDep):
    """Seeds the catalog with standard payment methods (Cash $, Cash EUR, Mobile Pay, Bank Transfers, Binance). Requires Admin role."""
    return await seed_payment_methods(db)


@router.post("/embed", response_model=PaymentMethodEmbedResponse, status_code=status.HTTP_200_OK)
async def embed_payment_methods_endpoint(
    db: DbDep,
    admin: AdminUserDep,
    payload: PaymentMethodEmbedRequest | None = None,
):
    """Generates gemini-embedding-2 vectors for payment methods. Requires Admin role.

    - Send `{"payment_method_id": "<uuid>"}` to embed a specific payment method.
    - Send `{}` or omit body to embed all payment methods that do not have vectors yet.
    - Set `"force": true` to regenerate vectors even if already present.
    """
    payment_method_id = payload.payment_method_id if payload else None
    force = payload.force if payload else False
    try:
        return await embed_payment_methods(db, payment_method_id=payment_method_id, force=force)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate embeddings: {str(e)}",
        )


@router.get("/", response_model=list[PaymentMethodRead])
async def list_payment_methods(db: DbDep, skip: int = 0, limit: int = 100):
    """Retrieves a paginated list of payment methods."""
    return await get_payment_methods(db, skip=skip, limit=limit)


@router.get("/{payment_method_id}", response_model=PaymentMethodRead)
async def read_payment_method(payment_method_id: str, db: DbDep):
    """Retrieves a payment method by its ID."""
    pm = await get_payment_method(db, payment_method_id)
    if not pm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment method with id '{payment_method_id}' not found",
        )
    return pm


@router.put("/{payment_method_id}", response_model=PaymentMethodRead)
async def modify_payment_method(
    payment_method_id: str, pm_in: PaymentMethodUpdate, db: DbDep, admin: AdminUserDep
):
    """Updates an existing payment method. Requires Admin role."""
    pm = await get_payment_method(db, payment_method_id)
    if not pm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment method with id '{payment_method_id}' not found",
        )
    return await update_payment_method(db, pm, pm_in)


@router.delete("/{payment_method_id}", status_code=status.HTTP_200_OK)
async def remove_payment_method(payment_method_id: str, db: DbDep, admin: AdminUserDep):
    """Deletes a payment method by its ID. Requires Admin role."""
    pm = await get_payment_method(db, payment_method_id)
    if not pm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment method with id '{payment_method_id}' not found",
        )
    await delete_payment_method(db, pm)
    return {
        "status": "success",
        "message": f"Payment method '{payment_method_id}' deleted successfully",
    }

