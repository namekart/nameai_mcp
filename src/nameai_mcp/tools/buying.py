"""Cart and purchases. Money comes from the name.ai wallet only; funds are added on name.ai, never here."""

from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from nameai_mcp.api import account as api
from nameai_mcp.schemas.inputs import Cents, Domain, Id, IdempotencyKey
from nameai_mcp.schemas.outputs import Cart, CartItem, CartRemoval, DomainOrderStatus, Order
from nameai_mcp.tools.annotations import DESTRUCTIVE, READ, WRITE


async def get_cart() -> Cart:
    """Show the user's closeout cart: items, total in US cents, and whether the wallet covers it."""
    return Cart.model_validate(await api.cart())


async def add_to_cart(domain: Domain, expected_price_cents: Cents) -> CartItem:
    """Put a catalogue domain in the cart and hold it for a few minutes. Nothing is charged.

    expected_price_cents is the price from search_catalogue or get_catalogue_domain. If the price has
    changed, the call is refused and the answer has the new price.
    """
    return CartItem.model_validate(await api.cart_add(domain, expected_price_cents))


async def remove_from_cart(cart_item_id: Id) -> CartRemoval:
    """Take an item out of the cart. cart_item_id comes from get_cart."""
    return CartRemoval.model_validate(await api.cart_remove(cart_item_id))


async def buy_domain(domain: Domain, expected_price_cents: Cents, idempotency_key: IdempotencyKey) -> Order:
    """Buy one catalogue domain now. THIS SPENDS REAL MONEY from the user's name.ai wallet.

    Before calling, tell the user the domain and the price and get a clear yes. If the wallet is short, the
    answer has a link where the user adds funds; cards cannot be added here. A name that could not be
    delivered is refunded to the wallet. Read `status` and `items` before telling the user it is theirs.
    """
    return Order.model_validate(await api.buy_domain(domain, expected_price_cents, idempotency_key))


async def buy_cart(
    cart_item_ids: Annotated[list[Id], Field(min_length=1, description="The items to buy, from get_cart.")],
    idempotency_key: IdempotencyKey,
) -> Order:
    """Buy items in the cart now. THIS SPENDS REAL MONEY from the user's name.ai wallet.

    Before calling, show the user every domain and the total from get_cart and get a clear yes. Only the listed
    items are bought. Each name has its own outcome in `items`: some can be delivered and others refunded.
    A name missing from `items` was not bought or charged: tell the user, and check get_cart for the reason.
    """
    return Order.model_validate(await api.buy_cart(cart_item_ids, idempotency_key))


async def get_order(order_id: Id) -> Order:
    """Show a purchase and the outcome for each domain in it. Use it when an order was still pending."""
    return Order.model_validate(await api.order(order_id))


async def get_domain_order_status(domain: Domain) -> DomainOrderStatus:
    """Show whether a domain is in the user's name.ai account and how their latest register, renew, restore or
    transfer orders for it went. Use it after the user says they confirmed and paid on name.ai; for buy_domain and
    buy_cart purchases use get_order. Nothing is changed.

    `orders` holds up to five orders, newest first, and older ones stay in it. Judge a purchase only by the order
    with the same `type` whose `created_at` is at or after the time the user started checkout. An order is usually
    recorded only after the registrar answers, so no such order does NOT
    prove that nothing was paid or that a card was declined.
    Never tell the user to pay again because of this tool; suggest checking again shortly, or their orders on name.ai.

    `result` is about this domain: pending, held (waiting for name.ai staff), fulfilled, failed or cancelled (by the
    user or name.ai, or because it expired unpaid or the payment was refused in review).
    `payment` is about the whole order, which can hold other domains, and can be null (not known): created (no
    payment recorded yet), awaiting_balance (part of the price is still to be paid), paid or captured (money taken),
    payment_failed, verification_pending (money taken, under review), held (money taken, name.ai staff must act),
    captured_unfulfilled (money taken, delivery not confirmed: name.ai will deliver or refund it), refund_pending,
    paid_partial (some domains delivered, others not), partially_refunded, refunded. With awaiting_balance, or
    `result` pending or cancelled beside any payment that took money or returned it, send the user to their orders
    on name.ai.
    `held` beside refunded means the money went back and staff are no longer working on it; beside
    partially_refunded, check the orders page.
    If a register or transfer order failed but the domain is now `in_portfolio`, it may have been delivered
    after all: say so. For renew and restore go by `result`; `in_portfolio` proves nothing there.

    For a transfer, `fulfilled` only means it was submitted. If the newest transfer order is fulfilled, read
    `transfer.status` (`transfer` can be null, then the status is not known): pending, initiated, in_review (the
    domain's contact may have to approve an email), approved, completed, failed, rejected or cancelled. Say it is
    complete only when it is completed and `in_portfolio` is true; completed without `in_portfolio` needs a check on
    name.ai.
    """
    return DomainOrderStatus.model_validate(await api.domain_status(domain))


def register(mcp: MCPServer) -> None:
    mcp.tool(title="Show cart", annotations=READ)(get_cart)
    mcp.tool(title="Add to cart", annotations=WRITE)(add_to_cart)
    mcp.tool(title="Remove from cart", annotations=DESTRUCTIVE)(remove_from_cart)
    mcp.tool(title="Buy a domain", annotations=DESTRUCTIVE)(buy_domain)
    mcp.tool(title="Buy cart items", annotations=DESTRUCTIVE)(buy_cart)
    mcp.tool(title="Order status", annotations=READ)(get_order)
    mcp.tool(title="Domain order status", annotations=READ)(get_domain_order_status)
