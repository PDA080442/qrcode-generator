"""Linear barcodes. The set is fixed in shared/qr-provisional.json (OD-12 is 2D only).

Checksums: EAN-13, EAN-8, UPC-A, Code 128 (mod 103), Code 39 (mod 43), ITF (mod 10).
"""

from __future__ import annotations

from apps.codes.provisional import load_provisional

_CODE39_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%"
_CODE39 = {
    "0": "nnnwwnwnn",
    "1": "wnnwnnnnw",
    "2": "nnwwnnnnw",
    "3": "wnwwnnnnn",
    "4": "nnnwwnnnw",
    "5": "wnnwwnnnn",
    "6": "nnwwwnnnn",
    "7": "nnnwnnwnw",
    "8": "wnnwnnwnn",
    "9": "nnwwnnwnn",
    "A": "wnnnnwnnw",
    "B": "nnwnnwnnw",
    "C": "wnwnnwnnn",
    "D": "nnnnwwnnw",
    "E": "wnnnwwnnn",
    "F": "nnwnwwnnn",
    "G": "nnnnnwwnw",
    "H": "wnnnnwwnn",
    "I": "nnwnnwwnn",
    "J": "nnnnwwwnn",
    "K": "wnnnnnnww",
    "L": "nnwnnnnww",
    "M": "wnwnnnnwn",
    "N": "nnnnwnnww",
    "O": "wnnnwnnwn",
    "P": "nnwnwnnwn",
    "Q": "nnnnnnwww",
    "R": "wnnnnnwwn",
    "S": "nnwnnnwwn",
    "T": "nnnnwnwwn",
    "U": "wwnnnnnnw",
    "V": "nwwnnnnnw",
    "W": "wwwnnnnnn",
    "X": "nwnnwnnnw",
    "Y": "wwnnwnnnn",
    "Z": "nwwnwnnnn",
    "-": "nwnnnnwnw",
    ".": "wwnnnnwnn",
    " ": "nwwnnnwnn",
    "$": "nwnwnwnnn",
    "/": "nwnwnnnwn",
    "+": "nwnnnwnwn",
    "%": "nnnwnwnwn",
    "*": "nwnnwnwnn",
}
_ITF = {
    "0": "nnwwn",
    "1": "wnnnw",
    "2": "nwnnw",
    "3": "wwnnn",
    "4": "nnwnw",
    "5": "wnwnn",
    "6": "nwwnn",
    "7": "nnnww",
    "8": "wnnwn",
    "9": "nwnwn",
}
_EAN_L = (
    "0001101",
    "0011001",
    "0010011",
    "0111101",
    "0100011",
    "0110001",
    "0101111",
    "0111011",
    "0110111",
    "0001011",
)
_EAN_G = (
    "0100111",
    "0110011",
    "0011011",
    "0100001",
    "0011101",
    "0111001",
    "0000101",
    "0010001",
    "0001001",
    "0010111",
)
_EAN_R = (
    "1110010",
    "1100110",
    "1101100",
    "1000010",
    "1011100",
    "1001110",
    "1010000",
    "1000100",
    "1001000",
    "1110100",
)
_EAN_PARITY = (
    "LLLLLL",
    "LLGLGG",
    "LLGGLG",
    "LLGGGL",
    "LGLLGG",
    "LGGLLG",
    "LGGGLL",
    "LGLGLG",
    "LGLGGL",
    "LGGLGL",
)
# ISO/IEC 15417 patterns, values 0–106. Stop is the last entry.
_CODE128 = (
    "212222",
    "222122",
    "222221",
    "121223",
    "121322",
    "131222",
    "122213",
    "122312",
    "132212",
    "221213",
    "221312",
    "231212",
    "112232",
    "122132",
    "122231",
    "113222",
    "123122",
    "123221",
    "223211",
    "221132",
    "221231",
    "213212",
    "223112",
    "312131",
    "311222",
    "321122",
    "321221",
    "312212",
    "322112",
    "322211",
    "212123",
    "212321",
    "232121",
    "111323",
    "131123",
    "131321",
    "112313",
    "132113",
    "132311",
    "211313",
    "231113",
    "231311",
    "112133",
    "112331",
    "132131",
    "113123",
    "113321",
    "133121",
    "313121",
    "211331",
    "231131",
    "213113",
    "213311",
    "213131",
    "311123",
    "311321",
    "331121",
    "312113",
    "312311",
    "332111",
    "314111",
    "221411",
    "431111",
    "111224",
    "111422",
    "121124",
    "121421",
    "141122",
    "141221",
    "112214",
    "112412",
    "122114",
    "122411",
    "142112",
    "142211",
    "241211",
    "221114",
    "413111",
    "241112",
    "134111",
    "111242",
    "121142",
    "121241",
    "114212",
    "124112",
    "124211",
    "411212",
    "421112",
    "421211",
    "212141",
    "214121",
    "412121",
    "111143",
    "111341",
    "131141",
    "114113",
    "114311",
    "411113",
    "411311",
    "113141",
    "114131",
    "311141",
    "411131",
    "211412",
    "211214",
    "211232",
    "2331112",
)


def symbologies() -> list[str]:
    return list(load_provisional()["barcodeSymbologies"])


def ean13_check(body: str) -> str:
    if len(body) != 12 or not body.isdigit():
        raise ValueError("ean13")
    total = sum(int(ch) * (1 if index % 2 == 0 else 3) for index, ch in enumerate(body))
    return str((10 - total % 10) % 10)


def ean8_check(body: str) -> str:
    if len(body) != 7 or not body.isdigit():
        raise ValueError("ean8")
    total = sum(int(ch) * (3 if index % 2 == 0 else 1) for index, ch in enumerate(body))
    return str((10 - total % 10) % 10)


def upca_check(body: str) -> str:
    if len(body) != 11 or not body.isdigit():
        raise ValueError("upca")
    total = sum(int(ch) * (3 if index % 2 == 0 else 1) for index, ch in enumerate(body))
    return str((10 - total % 10) % 10)


def code39_check(text: str) -> str:
    total = 0
    for ch in text:
        if ch not in _CODE39_CHARS:
            raise ValueError("code39")
        total += _CODE39_CHARS.index(ch)
    return _CODE39_CHARS[total % 43]


def itf_check(digits: str) -> str:
    if not digits.isdigit() or not digits:
        raise ValueError("itf")
    total = 0
    for index, ch in enumerate(reversed(digits)):
        total += int(ch) * (3 if index % 2 == 0 else 1)
    return str((10 - total % 10) % 10)


def code128_check(values: list[int], start: int = 104) -> int:
    total = start
    for index, value in enumerate(values, start=1):
        total += index * value
    return total % 103


def _svg(bits: str) -> str:
    width = len(bits)
    rects: list[str] = []
    index = 0
    while index < width:
        if bits[index] != "1":
            index += 1
            continue
        start = index
        while index < width and bits[index] == "1":
            index += 1
        rects.append(f'<rect x="{start}" y="0" width="{index - start}" height="80"/>')
    body = "".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 80" '
        f'fill="#000000" role="img" aria-hidden="true">{body}</svg>'
    )


def _quiet(bits: str, modules: int = 10) -> str:
    return ("0" * modules) + bits + ("0" * modules)


def _ean_bits(left: str, right: str) -> str:
    return "101" + left + "01010" + right + "101"


def _code39_bits(pattern: str) -> str:
    bits = []
    for index, flag in enumerate(pattern):
        width = 3 if flag == "w" else 1
        bits.append(("1" if index % 2 == 0 else "0") * width)
    return "".join(bits) + "0"


def _code128_bits(pattern: str) -> str:
    bits = []
    for index, digit in enumerate(pattern):
        bits.append(("1" if index % 2 == 0 else "0") * int(digit))
    return "".join(bits)


def _complete_digits(text: str, size: int, check) -> str:
    digits = "".join(ch for ch in text if ch.isdigit())
    if len(digits) == size:
        if digits[-1] != check(digits[:-1]):
            raise ValueError("check")
        return digits
    if len(digits) == size - 1:
        return digits + check(digits)
    raise ValueError("digits")


def encode_barcode(symbology: str, text: str) -> dict:
    if symbology not in symbologies():
        raise ValueError("symbology")
    if symbology == "ean13":
        full = _complete_digits(text, 13, ean13_check)
        parity = _EAN_PARITY[int(full[0])]
        left = "".join(
            (_EAN_L if flag == "L" else _EAN_G)[int(full[index + 1])]
            for index, flag in enumerate(parity)
        )
        right = "".join(_EAN_R[int(full[index])] for index in range(7, 13))
        return _result(symbology, full, full[-1], _quiet(_ean_bits(left, right)))
    if symbology == "ean8":
        full = _complete_digits(text, 8, ean8_check)
        left = "".join(_EAN_L[int(ch)] for ch in full[:4])
        right = "".join(_EAN_R[int(ch)] for ch in full[4:])
        return _result(symbology, full, full[-1], _quiet(_ean_bits(left, right)))
    if symbology == "upca":
        full = _complete_digits(text, 12, upca_check)
        left = "".join(_EAN_L[int(ch)] for ch in full[:6])
        right = "".join(_EAN_R[int(ch)] for ch in full[6:])
        return _result(symbology, full, full[-1], _quiet(_ean_bits(left, right)))
    if symbology == "code128":
        raw = text.strip()
        if not raw or any(ord(ch) < 32 or ord(ch) > 126 for ch in raw):
            raise ValueError("code128")
        values = [ord(ch) - 32 for ch in raw]
        check = code128_check(values)
        symbols = [104, *values, check, 106]
        bits = "".join(_code128_bits(_CODE128[value]) for value in symbols)
        return _result(symbology, raw, str(check), _quiet(bits))
    if symbology == "code39":
        raw = text.strip().upper()
        if not raw or any(ch not in _CODE39_CHARS for ch in raw):
            raise ValueError("code39")
        check = code39_check(raw)
        full = f"*{raw}{check}*"
        bits = "".join(_code39_bits(_CODE39[ch]) for ch in full)
        return _result(symbology, raw + check, check, _quiet(bits[:-1]))
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits:
        raise ValueError("itf")
    if len(digits) % 2 == 0:
        digits = "0" + digits
    check = itf_check(digits)
    full = digits + check
    bits = ["1010"]
    for index in range(0, len(full), 2):
        bars = _ITF[full[index]]
        spaces = _ITF[full[index + 1]]
        for bar, space in zip(bars, spaces, strict=True):
            bits.append("1" * (3 if bar == "w" else 1))
            bits.append("0" * (3 if space == "w" else 1))
    bits.append("11101")
    return _result(symbology, full, check, _quiet("".join(bits)))


def _result(symbology: str, text: str, check: str, bits: str) -> dict:
    return {"symbology": symbology, "text": text, "check": check, "svg": _svg(bits)}
