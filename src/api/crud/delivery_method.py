import json
from pathlib import Path
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.delivery_method import DeliveryMethod
from api.schemas.delivery_method import DeliveryMethodCreate, DeliveryMethodUpdate
from utils.embeddings import get_embedding_client


async def get_delivery_method(db: AsyncSession, delivery_id: str) -> DeliveryMethod | None:
    stmt = select(DeliveryMethod).where(DeliveryMethod.id == delivery_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_delivery_methods(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[DeliveryMethod]:
    stmt = select(DeliveryMethod).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_delivery_method(db: AsyncSession, delivery_in: DeliveryMethodCreate) -> DeliveryMethod:
    delivery = DeliveryMethod(
        id=delivery_in.id or str(uuid.uuid4()),
        method=delivery_in.method,
        address=delivery_in.address,
        google_maps_link=delivery_in.google_maps_link,
    )
    db.add(delivery)
    await db.commit()
    await db.refresh(delivery)
    return delivery


async def update_delivery_method(
    db: AsyncSession, delivery: DeliveryMethod, delivery_in: DeliveryMethodUpdate
) -> DeliveryMethod:
    update_data = delivery_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(delivery, field, value)

    await db.commit()
    await db.refresh(delivery)
    return delivery


async def delete_delivery_method(db: AsyncSession, delivery: DeliveryMethod) -> None:
    await db.delete(delivery)
    await db.commit()


def load_seed_delivery_methods_data() -> list[dict]:
    """Loads seed delivery methods data from the external JSON file."""
    seed_file = Path(__file__).resolve().parent.parent / "data" / "delivery_methods_seed.json"
    if not seed_file.exists():
        return []
    with open(seed_file, "r", encoding="utf-8") as f:
        return json.load(f)


async def seed_delivery_methods(db: AsyncSession) -> dict:
    """Seeds the database with standard delivery methods if they do not already exist."""
    seed_data = load_seed_delivery_methods_data()
    created_items: list[str] = []
    existing_items: list[str] = []

    for item in seed_data:
        # Check by address description to distinguish delivery options cleanly
        stmt = select(DeliveryMethod).where(
            DeliveryMethod.method == item["method"],
            DeliveryMethod.address == item.get("address"),
        )
        result = await db.execute(stmt)
        existing_del = result.scalar_one_or_none()

        display_label = f"{item['method']} - {item.get('address')}"
        if existing_del:
            existing_items.append(display_label)
        else:
            new_del = DeliveryMethod(
                id=str(uuid.uuid4()),
                method=item["method"],
                address=item.get("address"),
                google_maps_link=item.get("google_maps_link"),
            )
            db.add(new_del)
            created_items.append(display_label)

    if created_items:
        await db.commit()

    return {
        "status": "success",
        "created_count": len(created_items),
        "existing_count": len(existing_items),
        "total_seeded": len(seed_data),
        "created": created_items,
    }


def build_delivery_method_text_for_embedding(deliv: DeliveryMethod) -> str:
    """Builds a semantic representation text for delivery method embedding calculation."""
    addr = f" Dirección o zona: {deliv.address}." if deliv.address else ""
    return f"Método de entrega: {deliv.method}.{addr}"


async def embed_delivery_methods(
    db: AsyncSession,
    delivery_method_id: str | None = None,
    force: bool = False,
) -> dict:
    """Generates gemini-embedding-2 vectors for delivery methods."""
    embeddings = get_embedding_client()

    if delivery_method_id:
        deliv = await get_delivery_method(db, delivery_method_id)
        if not deliv:
            raise ValueError(f"DeliveryMethod with id '{delivery_method_id}' not found")

        text_to_embed = build_delivery_method_text_for_embedding(deliv)
        vector = await embeddings.aembed_query(text_to_embed)
        deliv.gemini_embedding_2_vector = vector
        await db.commit()

        return {
            "total_processed": 1,
            "message": f"Successfully generated embedding for delivery method '{deliv.method}'",
            "updated_delivery_method_ids": [deliv.id],
        }

    stmt = select(DeliveryMethod)
    if not force:
        stmt = stmt.where(DeliveryMethod.gemini_embedding_2_vector.is_(None))

    result = await db.execute(stmt)
    delivs = list(result.scalars().all())

    if not delivs:
        return {
            "total_processed": 0,
            "message": "No delivery methods required embedding generation.",
            "updated_delivery_method_ids": [],
        }

    texts = [build_delivery_method_text_for_embedding(d) for d in delivs]
    vectors = await embeddings.aembed_documents(texts)

    updated_ids: list[str] = []
    for d, vector in zip(delivs, vectors):
        d.gemini_embedding_2_vector = vector
        updated_ids.append(d.id)

    await db.commit()

    return {
        "total_processed": len(updated_ids),
        "message": f"Successfully generated embeddings for {len(updated_ids)} delivery method(s).",
        "updated_delivery_method_ids": updated_ids,
    }
