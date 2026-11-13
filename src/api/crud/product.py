import json
from pathlib import Path
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.product import Product
from api.schemas.product import ProductCreate, ProductUpdate
from agents.sales_agent.nodes.sale_order_generator.schemas import ProductInfo
from utils.embeddings import get_embedding_client


async def get_product(db: AsyncSession, product_id: str) -> Product | None:
    stmt = select(Product).where(Product.id == product_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_products(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[Product]:
    stmt = select(Product).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_product(db: AsyncSession, product_in: ProductCreate) -> Product:
    product = Product(
        id=product_in.id or str(uuid.uuid4()),
        name=product_in.name,
        unit_price=product_in.unit_price,
        stock=product_in.stock,
        included_taxes=product_in.included_taxes,
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product


async def update_product(db: AsyncSession, product_id: str, product_in: ProductUpdate) -> Product | None:
    product = await get_product(db, product_id)
    if not product:
        return None

    update_data = product_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(product, field, value)

    await db.commit()
    await db.refresh(product)
    return product


async def delete_product(db: AsyncSession, product_id: str) -> bool:
    product = await get_product(db, product_id)
    if not product:
        return False
    await db.delete(product)
    await db.commit()
    return True


def load_seed_products_data() -> list[dict]:
    """Loads seed products data from the external JSON file."""
    seed_file = Path(__file__).resolve().parent.parent / "data" / "products_seed.json"
    if not seed_file.exists():
        return []
    with open(seed_file, "r", encoding="utf-8") as f:
        return json.load(f)


async def seed_products(db: AsyncSession, update_existing: bool = True) -> dict:
    """Seeds the database with video games and consoles from products_seed.json.
    
    If update_existing is True, existing products in the DB will have their stock,
    unit_price, and taxes updated to match the seed file.
    """
    seed_data = load_seed_products_data()
    created_names: list[str] = []
    updated_names: list[str] = []
    existing_names: list[str] = []

    for item in seed_data:
        stmt = select(Product).where(Product.name == item["name"])
        result = await db.execute(stmt)
        existing_product = result.scalar_one_or_none()

        stock_val = item.get("stock", 10)
        price_val = item.get("unit_price", 0.0)
        taxes_val = item.get("included_taxes", [16])

        if existing_product:
            if update_existing:
                existing_product.stock = stock_val
                existing_product.unit_price = price_val
                existing_product.included_taxes = taxes_val
                updated_names.append(item["name"])
            else:
                existing_names.append(item["name"])
        else:
            new_product = Product(
                id=str(uuid.uuid4()),
                name=item["name"],
                unit_price=price_val,
                stock=stock_val,
                included_taxes=taxes_val,
            )
            db.add(new_product)
            created_names.append(item["name"])

    if created_names or updated_names:
        await db.commit()

    return {
        "status": "success",
        "created_count": len(created_names),
        "updated_count": len(updated_names),
        "existing_count": len(existing_names),
        "total_seeded": len(seed_data),
        "created": created_names,
        "updated": updated_names,
    }


async def get_or_create_product(db: AsyncSession, product_data: ProductInfo) -> Product:
    """Finds or creates a product in the database."""
    product: Product | None = None
    if product_data.id:
        stmt = select(Product).where(Product.id == product_data.id)
        result = await db.execute(stmt)
        product = result.scalar_one_or_none()

    if not product and product_data.name:
        stmt = select(Product).where(Product.name == product_data.name)
        result = await db.execute(stmt)
        product = result.scalar_one_or_none()

    if product is None:
        product = Product(
            id=product_data.id or str(uuid.uuid4()),
            name=product_data.name,
            unit_price=product_data.unit_price,
            included_taxes=product_data.included_taxes or [],
        )
        db.add(product)
        await db.flush()
    else:
        product.unit_price = product_data.unit_price
        if product_data.included_taxes:
            product.included_taxes = product_data.included_taxes

    return product


def build_product_text_for_embedding(product: Product) -> str:
    """Builds a semantic representation text for embedding calculation."""
    taxes = ", ".join(f"{t}%" for t in (product.included_taxes or [])) or "Ninguno"
    return (
        f"Producto: {product.name}. "
        f"Precio unitario: ${product.unit_price:.2f} USD. "
        f"Stock disponible: {product.stock} unidades. "
        f"Impuestos incluidos: {taxes}."
    )


async def embed_products(
    db: AsyncSession,
    product_id: str | None = None,
    force: bool = False,
) -> dict:
    """Generates embeddings using gemini-embedding-2 and stores them in gemini_embedding_2_vector.

    - If product_id is specified: calculates and saves the embedding for that product only.
    - If product_id is None: calculates embeddings for products. If force=False, only processes
      products where gemini_embedding_2_vector is NULL. If force=True, processes all products.
    """
    embeddings = get_embedding_client()

    if product_id:
        product = await get_product(db, product_id)
        if not product:
            raise ValueError(f"Product with id '{product_id}' not found")

        text_to_embed = build_product_text_for_embedding(product)
        vector = await embeddings.aembed_query(text_to_embed)
        product.gemini_embedding_2_vector = vector
        await db.commit()

        return {
            "total_processed": 1,
            "message": f"Successfully generated embedding for product '{product.name}'",
            "updated_product_ids": [product.id],
        }

    # Query products to process
    stmt = select(Product)
    if not force:
        stmt = stmt.where(Product.gemini_embedding_2_vector.is_(None))

    result = await db.execute(stmt)
    products = list(result.scalars().all())

    if not products:
        return {
            "total_processed": 0,
            "message": "No products required embedding generation.",
            "updated_product_ids": [],
        }

    # Generate embeddings in batch for all products to process
    texts = [build_product_text_for_embedding(p) for p in products]
    vectors = await embeddings.aembed_documents(texts)

    updated_ids: list[str] = []
    for product, vector in zip(products, vectors):
        product.gemini_embedding_2_vector = vector
        updated_ids.append(product.id)

    await db.commit()

    return {
        "total_processed": len(updated_ids),
        "message": f"Successfully generated embeddings for {len(updated_ids)} product(s).",
        "updated_product_ids": updated_ids,
    }
