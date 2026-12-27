"""Turns a list from the API into tidy rows for a tool result."""

from __future__ import annotations

from typing import Any

import pandas as pd
from pydantic import BaseModel


def _trim(value: Any) -> Any:
    return (value.strip() or None) if isinstance(value, str) else value


def clean_rows(rows: Any, model: type[BaseModel], *, key: str) -> list[dict[str, Any]]:
    """Keep the model's fields, drop rows without `key` and repeats of it, trim text, turn NaN and "" into None."""
    columns = list(model.model_fields)
    records = [{c: _trim(r.get(c)) for c in columns} for r in rows or [] if isinstance(r, dict)]
    # dtype=object: otherwise one missing price turns every price in the column into a float.
    frame = pd.DataFrame(records, columns=columns, dtype=object)
    frame = frame.dropna(subset=[key]).drop_duplicates(subset=[key])
    return frame.where(frame.notna(), None).to_dict("records")
