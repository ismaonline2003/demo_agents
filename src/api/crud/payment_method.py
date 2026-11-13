import json
from pathlib import Path
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.payment_method import PaymentMethod
from api.schemas.payment_method import PaymentMethodCreate, PaymentMethodUpdate
from utils.embeddings import get_embedding_client


async def get_payment_method(db: AsyncSession, payment_method_id: str) -> PaymentMethod | None:
    stmt = select(PaymentMethod).where(PaymentMethod.id == payment_method_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_payment_methods(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[PaymentMethod]:
    stmt = select(PaymentMethod).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_payment_method(db: AsyncSession, pm_in: PaymentMethodCreate) -> PaymentMethod:
    pm = PaymentMethod(
        id=pm_in.id or str(uuid.uuid4()),
        name=pm_in.name,
        method=pm_in.method,
        details=pm_in.details,
    )
    db.add(pm)
    await db.commit()
    await db.refresh(pm)
    return pm


async def update_payment_method(
    db: AsyncSession, pm: PaymentMethod, pm_in: PaymentMethodUpdate
) -> PaymentMethod:
    update_data = pm_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(pm, field, value)

    await db.commit()
    await db.refresh(pm)
    return pm


async def delete_payment_method(db: AsyncSession, pm: PaymentMethod) -> None:
    await db.delete(pm)
    await db.commit()


def load_seed_payment_methods_data() -> list[dict]:
    """Loads seed payment methods data from the external JSON file."""
    seed_file = Path(__file__).resolve().parent.parent / "data" / "payment_methods_seed.json"
    if not seed_file.exists():
        return []
    with open(seed_file, "r", encoding="utf-8") as f:
        return json.load(f)


async def seed_payment_methods(db: AsyncSession) -> dict:
    """Seeds the database with standard payment methods if they do not already exist."""
    seed_data = load_seed_payment_methods_data()
    created_names: list[str] = []
    existing_names: list[str] = []

    for item in seed_data:
        stmt = select(PaymentMethod).where(PaymentMethod.name == item["name"])
        result = await db.execute(stmt)
        existing_pm = result.scalar_one_or_none()

        if existing_pm:
            existing_names.append(item["name"])
        else:
            new_pm = PaymentMethod(
                id=str(uuid.uuid4()),
                name=item["name"],
                method=item["method"],
                details=item.get("details"),
            )
            db.add(new_pm)
            created_names.append(item["name"])

    if created_names:
        await db.commit()

    return {
        "status": "success",
        "created_count": len(created_names),
        "existing_count": len(existing_names),
        "total_seeded": len(seed_data),
        "created": created_names,
    }


def build_payment_method_text_for_embedding(pm: PaymentMethod) -> str:
    """Builds a semantic representation text for payment method embedding calculation."""
    details = f" Detalles: {pm.details}." if pm.details else ""
    return f"Método de pago: {pm.name}. Tipo: {pm.method}.{details}"


async def embed_payment_methods(
    db: AsyncSession,
    payment_method_id: str | None = None,
    force: bool = False,
) -> dict:
    """Generates gemini-embedding-2 vectors for payment methods."""
    embeddings = get_embedding_client()

    if payment_method_id:
        pm = await get_payment_method(db, payment_method_id)
        if not pm:
            raise ValueError(f"PaymentMethod with id '{payment_method_id}' not found")

        text_to_embed = build_payment_method_text_for_embedding(pm)
        vector = await embeddings.aembed_query(text_to_embed)
        pm.gemini_embedding_2_vector = vector
        await db.commit()

        return {
            "total_processed": 1,
            "message": f"Successfully generated embedding for payment method '{pm.name}'",
            "updated_payment_method_ids": [pm.id],
        }

    stmt = select(PaymentMethod)
    if not force:
        stmt = stmt.where(PaymentMethod.gemini_embedding_2_vector.is_(None))

    result = await db.execute(stmt)
    pms = list(result.scalars().all())

    if not pms:
        return {
            "total_processed": 0,
            "message": "No payment methods required embedding generation.",
            "updated_payment_method_ids": [],
        }

    texts = [build_payment_method_text_for_embedding(p) for p in pms]
    vectors = await embeddings.aembed_documents(texts)

    updated_ids: list[str] = []
    for pm, vector in zip(pms, vectors):
        pm.gemini_embedding_2_vector = vector
        updated_ids.append(pm.id)

    await db.commit()

    return {
        "total_processed": len(updated_ids),
        "message": f"Successfully generated embeddings for {len(updated_ids)} payment method(s).",
        "updated_payment_method_ids": updated_ids,
    }
