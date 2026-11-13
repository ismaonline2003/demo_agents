import uuid
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.sale_order import SaleOrder, SaleOrderLine, SaleOrderPaymentMethod
from api.schemas.sale_order import SaleOrderCreate, SaleOrderUpdate
from api.crud.client import create_client, get_or_create_client
from api.crud.product import create_product, get_or_create_product
from agents.sales_agent.nodes.sale_order_generator.schemas import SaleOrderGeneratorData


def calculate_line_amounts(
    price_unit: float,
    quantity: int,
    discount: float,
    included_taxes: list[int] | None,
    currency_rate: float | None,
) -> tuple[float, float, float, float]:
    """Calculates line amounts for a sale order line according to business formulas.
    
    line_amount_without_taxes_usd = (price_unit * quantity) - (price_unit * quantity * (discount / 100))
    line_amount_without_taxes_bs  = line_amount_without_taxes_usd * rate
    line_total_usd                = line_amount_without_taxes_usd * (1 + sum(taxes) / 100)
    line_total_bs                 = line_total_usd * rate
    """
    rate = currency_rate if currency_rate is not None and currency_rate > 0 else 1.0

    # Base subtotal without taxes in USD
    base_amount = price_unit * quantity
    discount_amount = base_amount * (discount / 100.0)
    line_amount_without_taxes_usd = base_amount - discount_amount

    # Subtotal in Bs
    line_amount_without_taxes_bs = line_amount_without_taxes_usd * rate

    # Taxes: percentage sum (e.g., [16] -> factor 1 + 16/100 = 1.16)
    taxes = included_taxes or []
    taxes_sum = sum(taxes)
    tax_factor = 1.0 + (taxes_sum / 100.0)

    line_total_usd = line_amount_without_taxes_usd * tax_factor
    line_total_bs = line_total_usd * rate

    return (
        round(line_amount_without_taxes_usd, 4),
        round(line_amount_without_taxes_bs, 4),
        round(line_total_usd, 4),
        round(line_total_bs, 4),
    )


def recalculate_order_totals(order: SaleOrder) -> None:
    """Calculates and assigns order totals by summing its lines.
    
    order_amount_without_taxes_usd = sum of line_amount_without_taxes_usd of all lines
    order_amount_without_taxes_bs  = order_amount_without_taxes_usd * currency_rate
    order_amount_with_taxes_usd    = sum of line_total_usd of all lines
    order_amount_with_taxes_bs     = order_amount_with_taxes_usd * currency_rate
    """
    rate = order.currency_rate if order.currency_rate is not None and order.currency_rate > 0 else 1.0

    total_without_taxes_usd = sum(line.line_amount_without_taxes_usd for line in order.lines)
    total_without_taxes_bs = total_without_taxes_usd * rate

    total_with_taxes_usd = sum(line.line_total_usd for line in order.lines)
    total_with_taxes_bs = total_with_taxes_usd * rate

    order.order_amount_without_taxes_usd = round(total_without_taxes_usd, 4)
    order.order_amount_without_taxes_bs = round(total_without_taxes_bs, 4)
    order.order_amount_with_taxes_usd = round(total_with_taxes_usd, 4)
    order.order_amount_with_taxes_bs = round(total_with_taxes_bs, 4)


async def get_sale_order(db: AsyncSession, order_id: str) -> SaleOrder | None:
    """Retrieves an order with all its relationships loaded."""
    stmt = (
        select(SaleOrder)
        .options(
            selectinload(SaleOrder.lines).selectinload(SaleOrderLine.product),
            selectinload(SaleOrder.payment_methods),
            selectinload(SaleOrder.client),
        )
        .where(SaleOrder.id == order_id)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_sale_orders(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[SaleOrder]:
    """Lists orders with their relationships loaded."""
    stmt = (
        select(SaleOrder)
        .options(
            selectinload(SaleOrder.lines).selectinload(SaleOrderLine.product),
            selectinload(SaleOrder.payment_methods),
            selectinload(SaleOrder.client),
        )
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_sale_order_from_schema(db: AsyncSession, order_in: SaleOrderCreate) -> SaleOrder:
    """Creates an order from the SaleOrderCreate schema."""
    order_id = order_in.id or str(uuid.uuid4())
    client_id = order_in.client_id

    if not client_id and order_in.client_data:
        client = await create_client(db, order_in.client_data)
        client_id = client.id

    order = SaleOrder(
        id=order_id,
        order_date=order_in.order_date,
        state=order_in.state,
        client_id=client_id,
        currency_rate_id=order_in.currency_rate_id,
        currency_rate=order_in.currency_rate,
        currency_rate_date=order_in.currency_rate_date,
        delivery_id=order_in.delivery_id,
        delivery_method=order_in.delivery_method,
        delivery_address=order_in.delivery_address,
        delivery_google_maps_link=order_in.delivery_google_maps_link,
        observations=order_in.observations,
    )
    db.add(order)

    # Lines with automatic calculation
    for line_in in order_in.lines:
        prod_id = line_in.product_id
        taxes = line_in.included_taxes
        price_unit = line_in.price_unit

        if not prod_id and line_in.product:
            prod = await create_product(db, line_in.product)
            prod_id = prod.id
            if not taxes:
                taxes = prod.included_taxes
            if price_unit == 0.0:
                price_unit = prod.unit_price

        without_taxes_usd, without_taxes_bs, total_usd, total_bs = calculate_line_amounts(
            price_unit=price_unit,
            quantity=line_in.quantity,
            discount=line_in.discount,
            included_taxes=taxes,
            currency_rate=order.currency_rate,
        )

        line = SaleOrderLine(
            id=line_in.id or str(uuid.uuid4()),
            order_id=order.id,
            product_id=prod_id,
            price_unit=price_unit,
            quantity=line_in.quantity,
            included_taxes=taxes,
            discount=line_in.discount,
            line_amount_without_taxes_usd=without_taxes_usd,
            line_amount_without_taxes_bs=without_taxes_bs,
            line_total_usd=total_usd,
            line_total_bs=total_bs,
        )
        order.lines.append(line)

    # Payment methods
    for pm_in in order_in.payment_methods:
        pm = SaleOrderPaymentMethod(
            id=pm_in.id or str(uuid.uuid4()),
            order_id=order.id,
            name=pm_in.name,
            method=pm_in.method,
            details=pm_in.details,
        )
        order.payment_methods.append(pm)

    # Automatic calculation of order totals
    recalculate_order_totals(order)

    await db.commit()
    fetched_order = await get_sale_order(db, order.id)
    if fetched_order is None:
        raise RuntimeError("Failed to retrieve created sale order")
    return fetched_order


async def update_sale_order_from_schema(db: AsyncSession, order_id: str, order_in: SaleOrderUpdate) -> SaleOrder | None:
    """Updates an existing order."""
    order = await get_sale_order(db, order_id)
    if not order:
        return None

    update_dict = order_in.model_dump(exclude_unset=True, exclude={"lines", "payment_methods"})
    for field, value in update_dict.items():
        setattr(order, field, value)

    # If lines were provided, replace them with automatic calculation
    if order_in.lines is not None:
        order.lines.clear()
        for line_in in order_in.lines:
            prod_id = line_in.product_id
            taxes = line_in.included_taxes
            price_unit = line_in.price_unit

            if not prod_id and line_in.product:
                prod = await create_product(db, line_in.product)
                prod_id = prod.id
                if not taxes:
                    taxes = prod.included_taxes
                if price_unit == 0.0:
                    price_unit = prod.unit_price

            without_taxes_usd, without_taxes_bs, total_usd, total_bs = calculate_line_amounts(
                price_unit=price_unit,
                quantity=line_in.quantity,
                discount=line_in.discount,
                included_taxes=taxes,
                currency_rate=order.currency_rate,
            )

            line = SaleOrderLine(
                id=line_in.id or str(uuid.uuid4()),
                order_id=order.id,
                product_id=prod_id,
                price_unit=price_unit,
                quantity=line_in.quantity,
                included_taxes=taxes,
                discount=line_in.discount,
                line_amount_without_taxes_usd=without_taxes_usd,
                line_amount_without_taxes_bs=without_taxes_bs,
                line_total_usd=total_usd,
                line_total_bs=total_bs,
            )
            order.lines.append(line)

    # If currency_rate was updated without sending new lines, recalculate existing line amounts
    elif "currency_rate" in update_dict:
        for line in order.lines:
            without_taxes_usd, without_taxes_bs, total_usd, total_bs = calculate_line_amounts(
                price_unit=line.price_unit,
                quantity=line.quantity,
                discount=line.discount,
                included_taxes=line.included_taxes,
                currency_rate=order.currency_rate,
            )
            line.line_amount_without_taxes_usd = without_taxes_usd
            line.line_amount_without_taxes_bs = without_taxes_bs
            line.line_total_usd = total_usd
            line.line_total_bs = total_bs

    # If payment methods were provided, replace them
    if order_in.payment_methods is not None:
        order.payment_methods.clear()
        for pm_in in order_in.payment_methods:
            pm = SaleOrderPaymentMethod(
                id=pm_in.id or str(uuid.uuid4()),
                order_id=order.id,
                name=pm_in.name,
                method=pm_in.method,
                details=pm_in.details,
            )
            order.payment_methods.append(pm)

    # Recalculate order totals
    recalculate_order_totals(order)

    await db.commit()
    return await get_sale_order(db, order_id)


async def delete_sale_order(db: AsyncSession, order_id: str) -> bool:
    order = await get_sale_order(db, order_id)
    if not order:
        return False
    await db.delete(order)
    await db.commit()
    return True


async def upsert_sale_order(db: AsyncSession, data: SaleOrderGeneratorData) -> SaleOrder:
    """Inserts or updates a complete sale order with its lines and payment methods."""
    # 1. Manage client if provided
    client = None
    if data.client_data and (data.client_data.name or data.client_data.phone or data.client_data.rif_ci):
        client = await get_or_create_client(db, data.client_data)

    # Pre-resolve products to avoid flushing while attaching relationships to the order
    products_by_line_idx: dict[int, str] = {}
    for idx, line_data in enumerate(data.lines):
        product = await get_or_create_product(db, line_data.product)
        products_by_line_idx[idx] = product.id

    # 2. Check if order already exists by ID
    order: SaleOrder | None = None
    if data.id:
        stmt = (
            select(SaleOrder)
            .options(
                selectinload(SaleOrder.lines),
                selectinload(SaleOrder.payment_methods),
                selectinload(SaleOrder.client),
            )
            .where(SaleOrder.id == data.id)
        )
        result = await db.execute(stmt)
        order = result.scalar_one_or_none()

    order_id = data.id or (order.id if order else str(uuid.uuid4()))

    if order is None:
        order = SaleOrder(id=order_id)
        order.lines = []
        order.payment_methods = []
        db.add(order)

    # 3. Assign general attributes
    order.order_date = data.order_date
    order.state = data.state
    if client:
        order.client_id = client.id

    # Currency rate
    if data.currency_rate:
        order.currency_rate_id = data.currency_rate.id
        order.currency_rate = data.currency_rate.rate
        order.currency_rate_date = data.currency_rate.date

    # Delivery info
    if data.delivery_info:
        order.delivery_id = data.delivery_info.id
        order.delivery_method = data.delivery_info.method
        order.delivery_address = data.delivery_info.address
        order.delivery_google_maps_link = data.delivery_info.google_maps_link

    # Observations
    order.observations = data.observations

    # 4. Update order lines with automatic calculation
    order.lines.clear()
    for idx, line_data in enumerate(data.lines):
        product_id = products_by_line_idx[idx]

        without_taxes_usd, without_taxes_bs, total_usd, total_bs = calculate_line_amounts(
            price_unit=line_data.price_unit,
            quantity=line_data.quantity,
            discount=line_data.discount,
            included_taxes=line_data.included_taxes,
            currency_rate=order.currency_rate,
        )

        line = SaleOrderLine(
            id=line_data.id or str(uuid.uuid4()),
            order_id=order.id,
            product_id=product_id,
            price_unit=line_data.price_unit,
            quantity=line_data.quantity,
            included_taxes=line_data.included_taxes or [],
            discount=line_data.discount,
            line_amount_without_taxes_usd=without_taxes_usd,
            line_amount_without_taxes_bs=without_taxes_bs,
            line_total_usd=total_usd,
            line_total_bs=total_bs,
        )
        order.lines.append(line)

    # 5. Update payment methods
    order.payment_methods.clear()
    for pm_data in data.payment_methods:
        pm = SaleOrderPaymentMethod(
            id=pm_data.id or str(uuid.uuid4()),
            order_id=order.id,
            name=pm_data.name,
            method=pm_data.method,
            details=pm_data.details,
        )
        order.payment_methods.append(pm)

    # 6. Recalculate order totals consistently
    recalculate_order_totals(order)

    # Commit changes to database
    await db.commit()
    fetched_order = await get_sale_order(db, order.id)
    if fetched_order is None:
        raise RuntimeError("Failed to retrieve upserted sale order")
    return fetched_order
