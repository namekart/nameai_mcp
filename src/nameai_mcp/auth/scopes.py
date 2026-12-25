"""OAuth scopes. name.ai decides what a token may do; this list is what clients are told to ask for."""

# The only scope every connection must have. A user can leave every account area off and still connect.
REQUIRED = ["pricing:read"]

# scope -> (area on the name.ai consent page, level to pick)
AREAS = {
    "offers:read": ("Domain catalogue", "Read"),
    "cart:read": ("Cart", "Read"),
    "cart:write": ("Cart", "Write"),
    "orders:read": ("Orders and buying", "Read"),
    "orders:purchase": ("Orders and buying", "Write"),
    "backorders:read": ("Backorders", "Read"),
    "backorders:write": ("Backorders", "Write"),
    "brokerage:read": ("Brokerage requests", "Read"),
    "brokerage:write": ("Brokerage requests", "Write"),
    "listings:read": ("Your listings", "Read"),
    "listings:write": ("Your listings", "Write"),
    "sales:read": ("Your sales", "Read"),
}

SUPPORTED = [*REQUIRED, *AREAS]
