"""Native, model-free approval for a saved Giky API media rate."""

from decimal import Decimal
from hashlib import sha256
import json
import re

from agent_framework import RunContext, step, workflow
from pydantic import BaseModel, Field
from typing import Literal


RATE = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,12})?\Z")


class ReviewInput(BaseModel):
    catalog: dict
    slug: str = Field(min_length=1, max_length=128)
    operation: str = Field(min_length=1, max_length=32)
    resolution: str = Field(min_length=1, max_length=32)
    duration: int = Field(ge=0, le=3600, strict=True)
    when: dict
    output_count: int = Field(ge=1, le=100, strict=True)


class Decision(BaseModel):
    quote_id: str
    decision: Literal["approve", "decline"]


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def as_rate(value: object) -> Decimal:
    if not isinstance(value, str) or not RATE.fullmatch(value):
        raise ValueError("The selected rate must be a nonnegative decimal string.")
    return Decimal(value)


@step
async def prepare_quote(selection: ReviewInput) -> dict:
    catalog = selection.catalog
    if catalog.get("currency") != "USD" or not isinstance(catalog.get("models"), list):
        raise ValueError("Use an existing USD model catalog snapshot.")
    models = [row for row in catalog["models"] if isinstance(row, dict) and row.get("slug") == selection.slug]
    if len(models) != 1 or not isinstance(models[0].get("prices"), list):
        raise ValueError("Expected one selected model in the snapshot.")
    matching_rates = [
        rate for rate in models[0]["prices"]
        if isinstance(rate, dict)
        and rate.get("operation") == selection.operation
        and rate.get("resolution") == selection.resolution
        and type(rate.get("duration")) is int
        and rate["duration"] == selection.duration
        and canonical(rate.get("when", {})) == canonical(selection.when)
    ]
    if len(matching_rates) != 1:
        raise ValueError("Select exactly one rate variant before review.")
    rate = matching_rates[0]
    amount = as_rate(rate.get("amount"))
    unit = rate.get("unit")
    if unit == "image":
        units = selection.output_count
    elif unit == "second" and selection.duration > 0:
        units = selection.output_count * selection.duration
    else:
        raise ValueError("The selected unit and duration do not define a base estimate.")
    fee = rate.get("inputImageFee")
    if fee is not None:
        if not isinstance(fee, dict) or type(fee.get("free")) is not int or fee["free"] < 0:
            raise ValueError("The input-image fee schedule is malformed.")
        as_rate(fee.get("amount"))
        fee = {"amount": fee["amount"], "free": fee["free"]}
    quote = {
        "currency": "USD", "scope": "base amount for planning",
        "slug": selection.slug, "operation": selection.operation, "resolution": selection.resolution,
        "duration": selection.duration, "when": selection.when, "count": selection.output_count,
        "unit": unit, "units": units, "rate": rate["amount"], "base_amount": format(amount * units, "f"),
        "input_image_fee_schedule": fee,
    }
    return {**quote, "quote_id": sha256(canonical(quote).encode()).hexdigest()}


@workflow
async def review_saved_quote(selection: ReviewInput, ctx: RunContext) -> dict:
    quote = await prepare_quote(selection)
    decision = await ctx.request_info(
        quote, response_type=Decision, request_id=f"review:{quote['quote_id']}",
    )
    if decision.quote_id != quote["quote_id"]:
        return {"status": "stale_decision", "quote_id": quote["quote_id"]}
    if decision.decision == "decline":
        return {"status": "declined", "quote_id": quote["quote_id"]}
    return {"status": "approved_for_planning", "quote": quote}
