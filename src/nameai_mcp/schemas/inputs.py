"""Tool argument types. The patterns also keep a value from changing the API path it is put into."""

from typing import Annotated

from pydantic import Field

Domain = Annotated[
    str,
    Field(description='Full domain name, e.g. "example.com".', pattern=r"^[^\s/?#%\\.]+(\.[^\s/?#%\\.]+)+$", max_length=253),
]
Tld = Annotated[
    str, Field(description='TLD, e.g. "ai" or "com".', pattern=r"^\.?[^\s/?#%\\.]+(\.[^\s/?#%\\.]+)*$", max_length=64)
]
Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
Cents = Annotated[int, Field(gt=0, description="US cents: 2900 means $29.00.")]
Page = Annotated[int, Field(ge=1, description="Page number, 50 rows a page.")]
Cursor = Annotated[str | None, Field(description="next_cursor from the previous result.", max_length=1024)]
IdempotencyKey = Annotated[
    str,
    Field(
        description=(
            "A new UUID for each purchase the user approves. If the call fails or times out, repeat it with the "
            "SAME key: the same key never charges twice."
        ),
        pattern=r"^[A-Za-z0-9_-]{16,100}$",
    ),
]
