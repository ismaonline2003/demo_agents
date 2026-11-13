from fastapi import APIRouter, HTTPException, status
from api.db import DbDep
from api.auth import AdminUserDep
from api.schemas import CurrencyRateCreate, CurrencyRateUpdate, CurrencyRateRead
from api.crud import (
    create_currency_rate,
    get_currency_rate,
    get_currency_rates,
    update_currency_rate,
    delete_currency_rate,
    get_or_update_bcv_currency_rate,
)

router = APIRouter()


@router.post("/", response_model=CurrencyRateRead, status_code=status.HTTP_201_CREATED)
async def create_new_currency_rate(
    rate_in: CurrencyRateCreate, db: DbDep, admin: AdminUserDep
):
    """Creates a new currency rate record. Requires Admin role."""
    return await create_currency_rate(db, rate_in)


@router.post(
    "/update_current_currency_rate",
    response_model=CurrencyRateRead,
    status_code=status.HTTP_200_OK,
)
async def update_current_currency_rate(db: DbDep, admin: AdminUserDep):
    """Scrapes the official BCV site for the current USD exchange rate and stores it once per day. Requires Admin role.

    If already fetched today, returns the previously stored record without scraping again.
    """
    try:
        return await get_or_update_bcv_currency_rate(db)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Error fetching exchange rate from BCV: {str(e)}",
        )


@router.get("/", response_model=list[CurrencyRateRead])
async def list_currency_rates(db: DbDep, skip: int = 0, limit: int = 100):
    """Retrieves a paginated list of currency rates."""
    return await get_currency_rates(db, skip=skip, limit=limit)


@router.get("/{rate_id}", response_model=CurrencyRateRead)
async def read_currency_rate(rate_id: str, db: DbDep):
    """Retrieves a currency rate record by its ID."""
    rate = await get_currency_rate(db, rate_id)
    if not rate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Currency rate with id '{rate_id}' not found",
        )
    return rate


@router.put("/{rate_id}", response_model=CurrencyRateRead)
async def modify_currency_rate(
    rate_id: str, rate_in: CurrencyRateUpdate, db: DbDep, admin: AdminUserDep
):
    """Updates an existing currency rate record. Requires Admin role."""
    rate = await get_currency_rate(db, rate_id)
    if not rate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Currency rate with id '{rate_id}' not found",
        )
    return await update_currency_rate(db, rate, rate_in)


@router.delete("/{rate_id}", status_code=status.HTTP_200_OK)
async def remove_currency_rate(rate_id: str, db: DbDep, admin: AdminUserDep):
    """Deletes a currency rate record by its ID. Requires Admin role."""
    rate = await get_currency_rate(db, rate_id)
    if not rate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Currency rate with id '{rate_id}' not found",
        )
    await delete_currency_rate(db, rate)
    return {
        "status": "success",
        "message": f"Currency rate '{rate_id}' deleted successfully",
    }

