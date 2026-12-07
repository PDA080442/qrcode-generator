"""Draw a matrix. Drawing never flips a module."""

from __future__ import annotations

import base64
import io
import zipfile
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw

from apps.codes.checks import review
from apps.codes.lab import PRINT_FORMATS, assess, print_view
from apps.codes.matrix import encode_matrix
from apps.codes.payloads import build_payload, is_hex_color

FORMATS = {
    "svg": "image/svg+xml",
    "png": "image/png",
    "jpg": "image/jpeg",
    "pdf": "application/pdf",
    "webp": "image/webp",
    "eps": "application/postscript",
    "gif": "image/gif",
    "zip": "application/zip",
}


def _rgb(color: str) -> tuple[int, int, int]:
    if not is_hex_color(color):
        raise ValueError("color")
    return tuple(int(color[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def _mix(start: tuple[int, int, int], end: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(round(a + (b - a) * t) for a, b in zip(start, end, strict=True))  # type: ignore[return-value]


def _eyes(symbol: int) -> list[tuple[int, int]]:
    return [(0, 0), (symbol - 7, 0), (0, symbol - 7)]


def _in_eye(x: int, y: int, symbol: int, quiet: int) -> bool:
    sx, sy = x - quiet, y - quiet
    return any(bx <= sx < bx + 7 and by <= sy < by + 7 for bx, by in _eyes(symbol))


def _style(raw: dict | None) -> dict:
    style = {
        "foreground": "#000000",
        "background": "#ffffff",
        "gradientTo": None,
        "module": "square",
        "eye": "square",
        "frameText": "",
        "transparent": False,
        "logoScale": 0,
        "logoPng": b"",
    }
    if not raw:
        return style
    if "logoUrl" in raw:
        raise ValueError("logo-url")
    for key in ("foreground", "background"):
        if key in raw:
            if not is_hex_color(str(raw[key])):
                raise ValueError("color")
            style[key] = str(raw[key])
    if raw.get("gradientTo"):
        if not is_hex_color(str(raw["gradientTo"])):
            raise ValueError("color")
        style["gradientTo"] = str(raw["gradientTo"])
    if raw.get("module") in {"square", "rounded", "dot"}:
        style["module"] = raw["module"]
    if raw.get("eye") in {"square", "rounded", "circle"}:
        style["eye"] = raw["eye"]
    frame = str(raw.get("frameText", ""))[:80]
    style["frameText"] = frame
    style["transparent"] = bool(raw.get("transparent"))
    scale = float(raw.get("logoScale") or 0)
    if not 0 <= scale <= 0.45:
        raise ValueError("logo")
    style["logoScale"] = scale
    encoded = raw.get("logoPng") or ""
    if encoded:
        try:
            blob = base64.b64decode(encoded, validate=True)
        except Exception as exc:
            raise ValueError("logo") from exc
        if len(blob) > 512_000:
            raise ValueError("logo")
        style["logoPng"] = blob
        if scale == 0:
            style["logoScale"] = 0.2
    return style


def _frame_rows(style: dict) -> int:
    return 4 if style["frameText"] else 0


def svg_bytes(matrix: dict, style: dict, pixels: int) -> bytes:
    full = matrix["size"]
    extra = _frame_rows(style)
    side = pixels
    module = side / full
    height = side + extra * module
    fg = style["foreground"]
    bg = style["background"]
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{side:.0f}" height="{height:.0f}" '
        f'viewBox="0 0 {full} {full + extra}" role="img">',
    ]
    if style["gradientTo"]:
        parts.append(
            f'<defs><linearGradient id="qrgrad" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0" stop-color="{fg}"/>'
            f'<stop offset="1" stop-color="{style["gradientTo"]}"/></linearGradient></defs>'
        )
    if not style["transparent"]:
        parts.append(f'<rect width="{full}" height="{full + extra}" fill="{bg}"/>')
    for y, row in enumerate(matrix["modules"]):
        for x, cell in enumerate(row):
            if not cell:
                continue
            eye = _in_eye(x, y, matrix["symbolSize"], matrix["quiet"])
            shape = style["eye"] if eye else style["module"]
            fill = fg if eye or not style["gradientTo"] else "url(#qrgrad)"
            if shape == "dot" or (eye and shape == "circle"):
                parts.append(f'<circle cx="{x + 0.5}" cy="{y + 0.5}" r="0.42" fill="{fill}"/>')
            elif shape == "rounded":
                parts.append(
                    f'<rect x="{x + 0.08}" y="{y + 0.08}" width="0.84" height="0.84" '
                    f'rx="0.28" fill="{fill}"/>'
                )
            else:
                parts.append(f'<rect x="{x}" y="{y}" width="1" height="1" fill="{fill}"/>')
    if style["logoPng"] and style["logoScale"]:
        logo = round(matrix["symbolSize"] * style["logoScale"])
        origin = (full - logo) / 2
        href = "data:image/png;base64," + base64.b64encode(style["logoPng"]).decode("ascii")
        parts.append(
            f'<image href="{href}" x="{origin}" y="{origin}" width="{logo}" height="{logo}"/>'
        )
    if style["frameText"]:
        parts.append(
            f'<text x="{full / 2}" y="{full + extra - 1}" text-anchor="middle" '
            f'font-family="IBM Plex Sans, sans-serif" font-size="1.4" fill="{fg}">'
            f"{escape(style['frameText'])}</text>"
        )
    parts.append("</svg>")
    _ = module
    return "".join(parts).encode("utf-8")


def _raster(matrix: dict, style: dict, pixels: int) -> Image.Image:
    full = matrix["size"]
    extra = _frame_rows(style)
    scale = max(1, round(pixels / full))
    width = full * scale
    height = (full + extra) * scale
    bg = _rgb(style["background"])
    fg = _rgb(style["foreground"])
    end = _rgb(style["gradientTo"]) if style["gradientTo"] else None
    mode = "RGBA" if style["transparent"] else "RGB"
    background = (*bg, 0) if style["transparent"] else bg
    image = Image.new(mode, (width, height), background)
    draw = ImageDraw.Draw(image)
    for y, row in enumerate(matrix["modules"]):
        color = _mix(fg, end, y / max(1, full - 1)) if end else fg
        # Column gradient is applied per module below.
        del color
        for x, cell in enumerate(row):
            if not cell:
                continue
            eye = _in_eye(x, y, matrix["symbolSize"], matrix["quiet"])
            paint = fg if eye or end is None else _mix(fg, end, x / max(1, full - 1))
            if mode == "RGBA":
                paint = (*paint, 255)
            box = (x * scale, y * scale, (x + 1) * scale - 1, (y + 1) * scale - 1)
            shape = style["eye"] if eye else style["module"]
            if shape in {"dot", "circle"}:
                pad = max(1, scale // 8)
                draw.ellipse((box[0] + pad, box[1] + pad, box[2] - pad, box[3] - pad), fill=paint)
            elif shape == "rounded":
                draw.rounded_rectangle(box, radius=max(1, scale // 4), fill=paint)
            else:
                draw.rectangle(box, fill=paint)
    if style["logoPng"] and style["logoScale"]:
        logo = Image.open(io.BytesIO(style["logoPng"])).convert("RGBA")
        side = max(1, round(matrix["symbolSize"] * style["logoScale"] * scale))
        logo = logo.resize((side, side))
        origin = ((width - side) // 2, ((full * scale) - side) // 2)
        image.paste(logo, origin, logo)
    if style["frameText"]:
        fill = (*fg, 255) if mode == "RGBA" else fg
        draw.text(
            (width / 2, height - extra * scale / 2), style["frameText"], fill=fill, anchor="mm"
        )
    return image


def _save_raster(image: Image.Image, fmt: str, *, white: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    if fmt == "jpg":
        if image.mode == "RGBA":
            flat = Image.new("RGB", image.size, white)
            flat.paste(image, mask=image.getchannel("A"))
            image = flat
        image.convert("RGB").save(buf, format="JPEG", quality=90)
    elif fmt == "webp":
        image.save(buf, format="WEBP", quality=90)
    elif fmt == "gif":
        image.convert("P", palette=Image.Palette.ADAPTIVE, colors=64).save(buf, format="GIF")
    else:
        image.save(buf, format="PNG")
    return buf.getvalue()


def _pdf(matrix: dict, style: dict) -> bytes:
    full = matrix["size"]
    extra = _frame_rows(style)
    scale = 4
    width = (full + 0) * scale
    height = (full + extra) * scale
    fg = tuple(channel / 255 for channel in _rgb(style["foreground"]))
    bg = tuple(channel / 255 for channel in _rgb(style["background"]))
    end = (
        tuple(channel / 255 for channel in _rgb(style["gradientTo"]))
        if style["gradientTo"]
        else None
    )
    commands = [f"{bg[0]:.3f} {bg[1]:.3f} {bg[2]:.3f} rg", f"0 0 {width} {height} re f"]
    for y, row in enumerate(matrix["modules"]):
        for x, cell in enumerate(row):
            if not cell:
                continue
            eye = _in_eye(x, y, matrix["symbolSize"], matrix["quiet"])
            color = fg
            if end and not eye:
                t = x / max(1, full - 1)
                color = tuple(a + (b - a) * t for a, b in zip(fg, end, strict=True))
            py = (full + extra - y - 1) * scale
            commands.append(
                f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg "
                f"{x * scale} {py} {scale} {scale} re f"
            )
    stream = "\n".join(commands).encode("latin-1", errors="replace")
    objects = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    content_id = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    page_id = add(
        (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
            f"/Contents {content_id} 0 R /Resources << >> >>"
        ).encode()
    )
    # Parent id is fixed at 2 after we know the order. Rebuild with known ids.
    objects.clear()
    content_id = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    pages_id = 2
    page_id = add(
        (
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {width} {height}] "
            f"/Contents {content_id} 0 R >>"
        ).encode()
    )
    # pages object must be id 2. Currently content is 1 and page is 2. Swap by reconstructing.
    objects.clear()
    objects.append(b"")  # placeholder pages
    content_id = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    page_id = add(
        (
            f"<< /Type /Page /Parent 1 0 R /MediaBox [0 0 {width} {height}] "
            f"/Contents {content_id} 0 R >>"
        ).encode()
    )
    objects[0] = f"<< /Type /Pages /Count 1 /Kids [{page_id} 0 R] >>".encode()
    catalog_id = add(b"<< /Type /Catalog /Pages 1 0 R >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        out += f"{offset:010d} 00000 n \n".encode()
    trailer = f"trailer << /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
    out += f"{trailer}startxref\n{xref}\n%%EOF".encode()
    return bytes(out)


def _eps(matrix: dict, style: dict) -> bytes:
    full = matrix["size"]
    extra = _frame_rows(style)
    scale = 4
    width = full * scale
    height = (full + extra) * scale
    fg = tuple(channel / 255 for channel in _rgb(style["foreground"]))
    bg = tuple(channel / 255 for channel in _rgb(style["background"]))
    end = (
        tuple(channel / 255 for channel in _rgb(style["gradientTo"]))
        if style["gradientTo"]
        else None
    )
    lines = [
        "%!PS-Adobe-3.0 EPSF-3.0",
        f"%%BoundingBox: 0 0 {width} {height}",
        f"{bg[0]:.3f} {bg[1]:.3f} {bg[2]:.3f} setrgbcolor",
        f"0 0 {width} {height} rectfill",
    ]
    for y, row in enumerate(matrix["modules"]):
        for x, cell in enumerate(row):
            if not cell:
                continue
            eye = _in_eye(x, y, matrix["symbolSize"], matrix["quiet"])
            color = fg
            if end and not eye:
                t = x / max(1, full - 1)
                color = tuple(a + (b - a) * t for a, b in zip(fg, end, strict=True))
            py = (full + extra - y - 1) * scale
            lines.append(f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} setrgbcolor")
            lines.append(f"{x * scale} {py} {scale} {scale} rectfill")
    lines.append("showpage")
    return ("\n".join(lines) + "\n").encode("ascii")


def render_matrix(matrix: dict, style: dict, fmt: str, pixels: int) -> bytes:
    if fmt == "svg":
        return svg_bytes(matrix, style, pixels)
    if fmt == "pdf":
        return _pdf(matrix, style)
    if fmt == "eps":
        return _eps(matrix, style)
    image = _raster(matrix, style, pixels)
    white = _rgb(style["background"])
    if fmt == "png":
        return _save_raster(image, "png", white=white)
    if fmt == "jpg":
        return _save_raster(image, "jpg", white=white)
    if fmt == "webp":
        return _save_raster(image, "webp", white=white)
    if fmt == "gif":
        return _save_raster(image, "gif", white=white)
    if fmt == "zip":
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in ("svg", "png", "jpg", "pdf", "webp", "eps", "gif"):
                archive.writestr(
                    f"code.{name if name != 'jpg' else 'jpg'}",
                    render_matrix(matrix, style, name, pixels),
                )
        return buf.getvalue()
    raise ValueError("format")


def render_request(spec: dict) -> tuple[bytes, str]:
    kind = str(spec.get("kind", ""))
    if kind == "gost":
        raise ValueError("private")
    fields = spec.get("fields") or {}
    fmt = str(spec.get("format", "svg"))
    if fmt not in FORMATS:
        raise ValueError("format")
    style = _style(spec.get("style") or {})
    text = build_payload(kind, fields)
    matrix = encode_matrix(text, spec.get("ecc"), logo=bool(style["logoPng"]))
    report = assess(matrix, style, print_view(spec.get("print")))
    if fmt in PRINT_FORMATS and not report["printAllowed"]:
        raise ValueError("print")
    if not report["downloadAllowed"]:
        raise ValueError("lab")
    pixels = int(spec.get("pixels") or report["pixels"])
    if not 128 <= pixels <= 2048:
        raise ValueError("pixels")
    return render_matrix(matrix, style, fmt, pixels), FORMATS[fmt]


def warnings_for(spec: dict) -> list[str]:
    return review(_style(spec.get("style") or {}))
