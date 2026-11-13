from fastapi import APIRouter, HTTPException, status
from api.db import DbDep
from api.auth import AdminUserDep
from api.schemas import (
    ProductCreate,
    ProductUpdate,
    ProductRead,
    ProductEmbedRequest,
    ProductEmbedResponse,
)
from api.crud import (
    create_product,
    get_product,
    get_products,
    update_product,
    delete_product,
    seed_products,
    embed_products,
)

router = APIRouter()

@router.post("/", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_new_product(product_in: ProductCreate, db: DbDep, admin: AdminUserDep):
    """Creates a new product. Requires Admin role."""
    return await create_product(db, product_in)


@router.post("/seed", status_code=status.HTTP_201_CREATED)
async def seed_products_endpoint(db: DbDep, admin: AdminUserDep):
    """Seeds the catalog with 50 popular video games and gaming consoles (PS5, Switch 2, Xbox Series S/X). Requires Admin role."""
    return await seed_products(db)


@router.post("/embed", response_model=ProductEmbedResponse, status_code=status.HTTP_200_OK)
async def embed_products_endpoint(
    db: DbDep,
    admin: AdminUserDep,
    payload: ProductEmbedRequest | None = None,
):
    """Generates gemini-embedding-2 vectors for products. Requires Admin role.

    - Send `{"product_id": "<uuid>"}` to embed a specific product.
    - Send `{}` or omit body to embed all products that do not have vectors yet.
    - Set `"force": true` to regenerate vectors even if already present.
    """
    product_id = payload.product_id if payload else None
    force = payload.force if payload else False
    try:
        return await embed_products(db, product_id=product_id, force=force)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate embeddings: {str(e)}",
        )


@router.get("/", response_model=list[ProductRead])
async def list_products(db: DbDep, skip: int = 0, limit: int = 100):
    """Retrieves a paginated list of products."""
    return await get_products(db, skip=skip, limit=limit)


@router.get("/{product_id}", response_model=ProductRead)
async def read_product(product_id: str, db: DbDep):
    """Retrieves a product by its ID."""
    product = await get_product(db, product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with id '{product_id}' not found",
        )
    return product


@router.put("/{product_id}", response_model=ProductRead)
async def modify_product(
    product_id: str, product_in: ProductUpdate, db: DbDep, admin: AdminUserDep
):
    """Updates an existing product's details. Requires Admin role."""
    product = await update_product(db, product_id, product_in)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with id '{product_id}' not found",
        )
    return product


@router.delete("/{product_id}", status_code=status.HTTP_200_OK)
async def remove_product(product_id: str, db: DbDep, admin: AdminUserDep):
    """Deletes a product by its ID. Requires Admin role."""
    deleted = await delete_product(db, product_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with id '{product_id}' not found",
        )
    return {"status": "success", "message": f"Product '{product_id}' deleted successfully"}

