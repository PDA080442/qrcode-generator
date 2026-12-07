"""Flags for leads, reviews, and wallet. Bodies are not written to the log."""

from __future__ import annotations

from ninja import Field, Schema

from apps.codes.rf import accept_lead, accept_review, wallet_status
from infrastructure.errors import error_response


class LeadIn(Schema):
    name: str = ""
    contact: str = ""
    note: str = ""


class ReviewIn(Schema):
    score: int = 0
    note: str = ""
    links: list[str] = Field(default_factory=list)


def register(api) -> None:
    @api.post("/leads")
    def leads(request, body: LeadIn):
        try:
            result = accept_lead(body.name, body.contact, body.note)
        except ValueError as exc:
            return error_response(request, 422, fields={"request": str(exc.args[0])})
        if result["status"] == "disabled":
            return error_response(request, 403, code="leads_disabled")
        return {"status": result["status"], "id": result["id"]}

    @api.post("/reviews")
    def reviews(request, body: ReviewIn):
        try:
            result = accept_review(body.score, body.note, body.links)
        except ValueError as exc:
            return error_response(request, 422, fields={"request": str(exc.args[0])})
        if result["status"] == "held":
            return error_response(request, 403, code="reviews_held")
        public = {"status": result["status"], "route": result["route"]}
        if "id" in result:
            public["id"] = result["id"]
        if "targets" in result:
            public["targets"] = result["targets"]
        return public

    @api.get("/wallet")
    def wallet(request):
        return wallet_status()
