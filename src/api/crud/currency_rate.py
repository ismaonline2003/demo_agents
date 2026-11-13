from datetime import date as date_type
import re
import uuid
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.currency_rate import CurrencyRate
from api.schemas.currency_rate import CurrencyRateCreate, CurrencyRateUpdate


async def get_currency_rate(db: AsyncSession, rate_id: str) -> CurrencyRate | None:
    stmt = select(CurrencyRate).where(CurrencyRate.id == rate_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_currency_rates(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[CurrencyRate]:
    stmt = select(CurrencyRate).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_currency_rate(db: AsyncSession, rate_in: CurrencyRateCreate) -> CurrencyRate:
    rate = CurrencyRate(
        id=rate_in.id or str(uuid.uuid4()),
        rate=rate_in.rate,
        date=rate_in.date,
    )
    db.add(rate)
    await db.commit()
    await db.refresh(rate)
    return rate


async def update_currency_rate(
    db: AsyncSession, rate: CurrencyRate, rate_in: CurrencyRateUpdate
) -> CurrencyRate:
    update_data = rate_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(rate, field, value)

    await db.commit()
    await db.refresh(rate)
    return rate


async def delete_currency_rate(db: AsyncSession, rate: CurrencyRate) -> None:
    await db.delete(rate)
    await db.commit()


async def get_currency_rate_by_date(db: AsyncSession, target_date: str) -> CurrencyRate | None:
    """Finds an existing currency rate record for a given ISO date (YYYY-MM-DD)."""
    stmt = select(CurrencyRate).where(CurrencyRate.date == target_date)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def fetch_bcv_usd_rate() -> tuple[float, str]:
    """Scrapes the official BCV website for the current USD exchange rate and date.

    Returns:
        tuple[float, str]: The extracted USD rate and value date in YYYY-MM-DD format.
    """
    bcv_url = "https://www.bcv.org.ve/"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    }

    async with httpx.AsyncClient(verify=False, timeout=15.0) as client:
        response = await client.get(bcv_url, headers=headers)
        response.raise_for_status()
        html = response.text

    # Extract USD rate snippet inside id="dolar" section
    dolar_idx = html.find('id="dolar"')
    if dolar_idx == -1:
        dolar_idx = html.find("dolar")
    
    snippet = html[dolar_idx:dolar_idx + 1000] if dolar_idx != -1 else html
    rate_match = re.search(r"<strong[^>]*>\s*([0-9.,]+)\s*</strong>", snippet)
    if not rate_match:
        # Fallback search if class names or markup change
        rate_match = re.search(r"USD.*?<strong[^>]*>\s*([0-9.,]+)\s*</strong>", html, re.DOTALL)

    if not rate_match:
        raise ValueError("Could not extract USD rate from BCV page")

    raw_rate = rate_match.group(1).replace(".", "").replace(",", ".") if rate_match.group(1).count(",") > 0 and rate_match.group(1).count(".") > 0 else rate_match.group(1).replace(",", ".")
    rate_value = round(float(raw_rate), 4)

    # Extract date from BCV content attribute (e.g. content="2026-11-09T00:00:00-04:00")
    date_match = re.search(r'content=[\"\']([0-9]{4}-[0-9]{2}-[0-9]{2})', html)
    if date_match:
        date_str = date_match.group(1)
    else:
        date_str = date_type.today().isoformat()

    return rate_value, date_str


async def get_or_update_bcv_currency_rate(db: AsyncSession) -> CurrencyRate:
    """Retrieves today's currency rate or scrapes BCV once per day and stores it."""
    today_str = date_type.today().isoformat()

    # Check if a rate was already recorded today
    existing_today = await get_currency_rate_by_date(db, today_str)
    if existing_today:
        return existing_today

    # If not registered today, fetch rate and date from BCV
    rate_value, bcv_date = await fetch_bcv_usd_rate()

    # Check if a record already exists with the date reported by BCV
    existing_bcv = await get_currency_rate_by_date(db, bcv_date)
    if existing_bcv:
        return existing_bcv

    new_rate = CurrencyRate(
        id=str(uuid.uuid4()),
        rate=rate_value,
        date=bcv_date,
    )
    db.add(new_rate)
    await db.commit()
    await db.refresh(new_rate)
    return new_rate
