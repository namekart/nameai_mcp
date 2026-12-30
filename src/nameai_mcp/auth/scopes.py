"""OAuth scopes. name.ai decides what a token may do; this list is what clients are told to ask for."""

# The only scope every connection must have. A client may ask for no account area and still connect.
REQUIRED = ["pricing:read"]

# scope -> (account area, level), for error messages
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
    "dns:read": ("DNS records", "Read"),
}

SUPPORTED = [*REQUIRED, *AREAS]
