from fastapi import APIRouter, HTTPException, status
from api.db import DbDep
from api.schemas import SaleOrderCreate, SaleOrderUpdate, SaleOrderRead
from api.crud import (
    create_sale_order_from_schema,
    get_sale_order,
    get_sale_orders,
    update_sale_order_from_schema,
    delete_sale_order,
)

router = APIRouter()

@router.post("/", response_model=SaleOrderRead, status_code=status.HTTP_201_CREATED)
async def create_new_order(order_in: SaleOrderCreate, db: DbDep):
    """Creates a new complete sale order with lines and payment methods."""
    return await create_sale_order_from_schema(db, order_in)


@router.get("/", response_model=list[SaleOrderRead])
async def list_orders(db: DbDep, skip: int = 0, limit: int = 100):
    """Retrieves a paginated list of sale orders."""
    return await get_sale_orders(db, skip=skip, limit=limit)


@router.get("/{order_id}", response_model=SaleOrderRead)
async def read_order(order_id: str, db: DbDep):
    """Retrieves a complete sale order by its ID."""
    order = await get_sale_order(db, order_id)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sale order with id '{order_id}' not found",
        )
    return order


@router.put("/{order_id}", response_model=SaleOrderRead)
async def modify_order(order_id: str, order_in: SaleOrderUpdate, db: DbDep):
    """Updates an existing sale order."""
    order = await update_sale_order_from_schema(db, order_id, order_in)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sale order with id '{order_id}' not found",
        )
    return order


@router.delete("/{order_id}", status_code=status.HTTP_200_OK)
async def remove_order(order_id: str, db: DbDep):
    """Deletes a sale order by its ID."""
    deleted = await delete_sale_order(db, order_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sale order with id '{order_id}' not found",
        )
    return {"status": "success", "message": f"Sale order '{order_id}' deleted successfully"}
