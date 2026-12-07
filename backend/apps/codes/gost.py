"""GOST R 56042-2014 payment string, encoding marker ST00012 (UTF-8).

The wizard set was checked against the standard's service block and the
attributes banks read: required recipient block, amount in kopecks, purpose,
then the optional tax attributes. Other attributes from the standard are not
offered here. The account key follows the Central Bank control-key rule
(letter No. 515, later account regulations): the last three digits of the BIK,
or 0 plus digits 5–6 when the BIK ends in 000, concatenated with the account,
weighted by the repeating series 7, 1, 3, must be divisible by 10.
"""

from __future__ import annotations

import re

_WEIGHTS = (7, 1, 3) * 8
_INN10 = (2, 4, 10, 3, 5, 9, 4, 6, 8)
_INN12_A = (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
_INN12_B = (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
_KPP = re.compile(r"^\d{4}[\dA-Z]{2}\d{3}$")
_SEPARATOR = re.compile(r"[|\r\n]")

ORDER = (
    "Name",
    "PersonalAcc",
    "BankName",
    "BIC",
    "CorrespAcc",
    "Sum",
    "Purpose",
    "PayeeINN",
    "KPP",
    "CBC",
    "OKTMO",
)
REQUIRED = ORDER[:7]
OPTIONAL = ORDER[7:]
LIMITS = {
    "Name": 160,
    "PersonalAcc": 20,
    "BankName": 45,
    "BIC": 9,
    "CorrespAcc": 20,
    "Sum": 18,
    "Purpose": 210,
    "PayeeINN": 12,
    "KPP": 9,
    "CBC": 20,
    "OKTMO": 11,
}
_ALIASES = {
    "name": "Name",
    "personalacc": "PersonalAcc",
    "personal_acc": "PersonalAcc",
    "bankname": "BankName",
    "bank_name": "BankName",
    "bic": "BIC",
    "bik": "BIC",
    "correspacc": "CorrespAcc",
    "corresp_acc": "CorrespAcc",
    "sum": "Sum",
    "purpose": "Purpose",
    "payeeinn": "PayeeINN",
    "inn": "PayeeINN",
    "kpp": "KPP",
    "cbc": "CBC",
    "kbk": "CBC",
    "oktmo": "OKTMO",
}


def account_key_ok(bik: str, account: str) -> bool:
    if not (len(bik) == 9 and bik.isdigit() and len(account) == 20 and account.isdigit()):
        return False
    prefix = ("0" + bik[4:6]) if bik[6:] == "000" else bik[6:]
    row = prefix + account
    total = sum(int(digit) * _WEIGHTS[index] for index, digit in enumerate(row))
    return total % 10 == 0


def inn_ok(value: str) -> bool:
    if len(value) == 10 and value.isdigit():
        check = sum(int(value[i]) * _INN10[i] for i in range(9))
        return (check % 11) % 10 == int(value[9])
    if len(value) == 12 and value.isdigit():
        first = sum(int(value[i]) * _INN12_A[i] for i in range(10))
        second = sum(int(value[i]) * _INN12_B[i] for i in range(11))
        return (first % 11) % 10 == int(value[10]) and (second % 11) % 10 == int(value[11])
    return False


def _canon(fields: dict) -> dict[str, str]:
    found: dict[str, str] = {}
    for key, value in fields.items():
        raw_key = str(key)
        name = _ALIASES.get(raw_key.lower(), raw_key if raw_key in ORDER else "")
        if not name or name in found:
            continue
        found[name] = str(value or "")
    return found


def _clean(name: str, raw: str) -> str:
    if name in {"PersonalAcc", "BIC", "CorrespAcc", "Sum", "PayeeINN", "CBC", "OKTMO"}:
        return "".join(ch for ch in raw if ch.isdigit())
    if name == "KPP":
        return "".join(ch for ch in raw.upper() if ch.isalnum())
    return raw.strip()


def validate_gost(fields: dict) -> dict:
    """Return critical issues, warnings, and the cleaned attribute map."""
    if not isinstance(fields, dict):
        return {
            "critical": [{"code": "required", "field": "Name"}],
            "warnings": [],
            "values": {},
        }
    values = {name: _clean(name, raw) for name, raw in _canon(fields).items()}
    critical: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    def add(code: str, field: str, warning: bool = False) -> None:
        bucket = warnings if warning else critical
        bucket.append({"code": code, "field": field})

    for name in ORDER:
        value = values.get(name, "")
        if _SEPARATOR.search(value):
            add("separator", name)
        if len(value) > LIMITS[name]:
            add("length", name)
    for name in REQUIRED:
        if not values.get(name):
            add("required", name)
    bik = values.get("BIC", "")
    if bik and not (len(bik) == 9 and bik.isdigit()):
        add("bik", "BIC")
    for account_field in ("PersonalAcc", "CorrespAcc"):
        account = values.get(account_field, "")
        if not account:
            continue
        if not (len(account) == 20 and account.isdigit()):
            add("account", account_field)
        elif len(bik) == 9 and bik.isdigit() and not account_key_ok(bik, account):
            add("key", account_field)
    corresp = values.get("CorrespAcc", "")
    key_failed = any(
        item["field"] == "CorrespAcc" and item["code"] in {"account", "key"} for item in critical
    )
    if len(corresp) == 20 and not corresp.startswith("301") and not key_failed:
        add("corresp-prefix", "CorrespAcc", warning=True)
    inn = values.get("PayeeINN", "")
    if inn and not inn_ok(inn):
        add("inn", "PayeeINN")
    kpp = values.get("KPP", "")
    if kpp and not _KPP.fullmatch(kpp):
        add("kpp", "KPP")
    kbk = values.get("CBC", "")
    if kbk and not (len(kbk) == 20 and kbk.isdigit()):
        add("kbk", "CBC")
    oktmo = values.get("OKTMO", "")
    if oktmo and not (len(oktmo) in {8, 11} and oktmo.isdigit()):
        add("oktmo", "OKTMO")
    amount = values.get("Sum", "")
    raw_sum = str(_canon(fields).get("Sum", ""))
    if raw_sum.strip() and any(ch in raw_sum for ch in ".,- "):
        add("sum", "Sum")
    elif amount and not amount.isdigit():
        add("sum", "Sum")
    elif amount == "0":
        add("sum-zero", "Sum", warning=True)
    return {"critical": critical, "warnings": warnings, "values": values}


def build_gost(fields: dict) -> str:
    verdict = validate_gost(fields)
    if verdict["critical"]:
        raise ValueError(verdict["critical"][0]["code"])
    parts = ["ST00012"]
    for name in ORDER:
        value = verdict["values"].get(name, "")
        if name in REQUIRED or value:
            parts.append(f"{name}={value}")
    return "|".join(parts)
