"""Kinds that stay in the browser and are not written to the cabinet."""

PRIVATE_KINDS = frozenset(
    {
        "text",
        "vcard",
        "wifi",
        "email",
        "sms",
        "tel",
        "geo",
        "event",
        "crypto",
        "mark",
        "payment",
        "gost",
    }
)
CLOUD_KINDS = frozenset({"url", "social", "form", "review", "gs1"})


def cloud_allowed(kind: str, payload: str) -> bool:
    if kind not in CLOUD_KINDS:
        return False
    head = payload.lstrip()[:12].upper()
    if head.startswith(("WIFI:", "BEGIN:VCARD", "ST0001")):
        return False
    return True
