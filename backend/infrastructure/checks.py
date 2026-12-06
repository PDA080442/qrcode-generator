"""Schema checks that keep file bytes out of PostgreSQL."""

from __future__ import annotations

from django.apps import apps
from django.core.checks import Error, Tags, register


def check_no_binary_fields(app_configs, **kwargs):
    errors = []
    for model in apps.get_models():
        app_name = model._meta.app_config.name
        if not app_name.startswith("apps."):
            continue
        for field in model._meta.fields:
            if field.get_internal_type() == "BinaryField":
                errors.append(
                    Error(
                        "File bytes belong in object storage, not in a BYTEA column.",
                        hint="Store metadata in PostgreSQL and bytes via infrastructure.storage.",
                        obj=f"{model._meta.label}.{field.name}",
                        id="qr.E001",
                    )
                )
    return errors


_registered = False


def register_checks() -> None:
    global _registered
    if _registered:
        return
    register(check_no_binary_fields, Tags.models)
    _registered = True
