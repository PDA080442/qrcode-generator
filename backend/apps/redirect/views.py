"""Reserved public path. The redirect itself is a later phase and is not frozen here."""

from django.shortcuts import render


def redirect_reserved(request, key: str):
    del key
    response = render(request, "redirect_reserved.html", status=404)
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Cache-Control"] = "no-store"
    return response
