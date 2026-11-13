import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.client import Client
from api.schemas.client import ClientCreate, ClientUpdate
from agents.sales_agent.nodes.sale_order_generator.schemas import ClientInfo


async def get_client(db: AsyncSession, client_id: str) -> Client | None:
    stmt = select(Client).where(Client.id == client_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_clients(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[Client]:
    stmt = select(Client).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_client(db: AsyncSession, client_in: ClientCreate) -> Client:
    client = Client(
        id=client_in.id or str(uuid.uuid4()),
        name=client_in.name,
        phone=client_in.phone,
        address=client_in.address,
        rif_ci=client_in.rif_ci,
        email=client_in.email,
        google_maps_link=client_in.google_maps_link,
        city=client_in.city,
        country=client_in.country,
    )
    db.add(client)
    await db.commit()
    await db.refresh(client)
    return client


async def update_client(db: AsyncSession, client_id: str, client_in: ClientUpdate) -> Client | None:
    client = await get_client(db, client_id)
    if not client:
        return None

    update_data = client_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(client, field, value)

    await db.commit()
    await db.refresh(client)
    return client


async def delete_client(db: AsyncSession, client_id: str) -> bool:
    client = await get_client(db, client_id)
    if not client:
        return False
    await db.delete(client)
    await db.commit()
    return True


async def get_or_create_client(db: AsyncSession, client_data: ClientInfo) -> Client:
    """Finds a client by ID, phone, or rif_ci; creates one if not found."""
    client: Client | None = None

    if client_data.id:
        stmt = select(Client).where(Client.id == client_data.id)
        result = await db.execute(stmt)
        client = result.scalar_one_or_none()

    if not client and client_data.phone:
        stmt = select(Client).where(Client.phone == client_data.phone)
        result = await db.execute(stmt)
        client = result.scalar_one_or_none()

    if not client and client_data.rif_ci:
        stmt = select(Client).where(Client.rif_ci == client_data.rif_ci)
        result = await db.execute(stmt)
        client = result.scalar_one_or_none()

    if client is None:
        client = Client(
            id=client_data.id or str(uuid.uuid4()),
            name=client_data.name,
            phone=client_data.phone,
            address=client_data.address,
            rif_ci=client_data.rif_ci,
            email=client_data.email,
            google_maps_link=client_data.google_maps_link,
            city=client_data.city,
            country=client_data.country,
        )
        db.add(client)
        await db.flush()
    else:
        # Update fields if they changed or new ones were provided
        if client_data.name:
            client.name = client_data.name
        if client_data.address:
            client.address = client_data.address
        if client_data.rif_ci:
            client.rif_ci = client_data.rif_ci
        if client_data.email:
            client.email = client_data.email
        if client_data.google_maps_link:
            client.google_maps_link = client_data.google_maps_link
        if client_data.city:
            client.city = client_data.city
        if client_data.country:
            client.country = client_data.country

    return client
