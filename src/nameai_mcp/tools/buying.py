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
    """Show whether a domain is in the user's name.ai account and how their latest register, renew or transfer
    orders for it went. Use it after the user says they confirmed and paid on name.ai. Nothing is changed.

    An empty `orders` does NOT prove nothing was paid: an order is recorded only after the registrar answers.
    Never tell the user to pay again; suggest checking again shortly, or their orders on name.ai.
    Each order has `payment`: created (not paid), paid or captured (money taken), payment_failed,
    verification_pending (money taken, under review), captured_unfulfilled or refund_pending (money taken, not
    delivered, a refund is due), held (name.ai staff must act before delivery), paid_partial (some names in
    the order were delivered, others were not), partially_refunded, refunded. `result` is pending, held (name.ai
    staff must act), fulfilled or failed. For a transfer, `fulfilled` only means it was submitted: read `transfer.status`, and it
    is complete only when that is "completed".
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
