import { buildGost } from "./gost";
import { acceptSbp } from "./sbp";

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const SLUG = /^[A-Za-z0-9._-]{1,64}$/;
const GTIN_BODY = /^\d{13}$/;
const GS1_PART = /^[A-Za-z0-9-]{1,20}$/;
const STAMP = /^\d{8}T\d{6}Z$/;
const BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
const BECH32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l";

const SOCIAL: Record<string, string> = {
  vk: "https://vk.com/{value}",
  telegram: "https://t.me/{value}",
  instagram: "https://instagram.com/{value}",
  youtube: "https://www.youtube.com/@{value}",
  rutube: "https://rutube.ru/video/{value}",
  vkvideo: "https://vk.com/video{value}",
};

export type PayloadFields = Record<string, string | boolean>;

export const PRIVATE_KINDS = new Set([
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
]);

function pyQuote(value: string): string {
  return encodeURIComponent(value).replace(
    /[!'()*~]/g,
    (ch) => `%${ch.charCodeAt(0).toString(16).toUpperCase()}`,
  );
}

export function normalizeUrl(raw: string): string {
  const text = raw.trim();
  if (!text) {
    throw new Error("empty");
  }
  const lowered = text.toLowerCase();
  if (lowered.startsWith("javascript:") || lowered.startsWith("data:")) {
    throw new Error("scheme");
  }
  const withScheme = text.includes("://") ? text : `https://${text}`;
  let url: URL;
  try {
    url = new URL(withScheme);
  } catch {
    throw new Error("scheme");
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("scheme");
  }
  const hostStart = withScheme.indexOf("://") + 3;
  const marker = withScheme.slice(hostStart).search(/[/?#]/);
  const hadPath = marker !== -1 && withScheme[hostStart + marker] === "/";
  const path = hadPath ? url.pathname : "";
  const auth = url.username
    ? `${url.username}${url.password ? `:${url.password}` : ""}@`
    : "";
  const host = url.hostname + (url.port ? `:${url.port}` : "");
  return `${url.protocol}//${auth}${host}${path}${url.search}${url.hash}`;
}

function escapeWifi(value: string): string {
  return value
    .replaceAll("\\", "\\\\")
    .replaceAll(";", "\\;")
    .replaceAll(",", "\\,")
    .replaceAll(":", "\\:")
    .replaceAll('"', '\\"');
}

function escapeText(value: string): string {
  return value
    .replaceAll("\\", "\\\\")
    .replaceAll("\r\n", "\\n")
    .replaceAll("\n", "\\n")
    .replaceAll(",", "\\,")
    .replaceAll(";", "\\;");
}

export function phoneE164(raw: string): string {
  let digits = raw.replace(/\D/g, "");
  if (digits.startsWith("8")) {
    digits = `7${digits.slice(1)}`;
  }
  if (digits.length !== 11 || !digits.startsWith("7")) {
    throw new Error("phone");
  }
  return `+${digits}`;
}

async function sha256(data: Uint8Array): Promise<Uint8Array> {
  const buffer = data.buffer.slice(
    data.byteOffset,
    data.byteOffset + data.byteLength,
  );
  const digest = await crypto.subtle.digest("SHA-256", buffer as ArrayBuffer);
  return new Uint8Array(digest);
}

function b58decode(text: string): Uint8Array {
  if (!text || [...text].some((ch) => !BASE58.includes(ch))) {
    throw new Error("address");
  }
  let value = 0n;
  for (const ch of text) {
    value = value * 58n + BigInt(BASE58.indexOf(ch));
  }
  let hex = value.toString(16);
  if (hex.length % 2) {
    hex = `0${hex}`;
  }
  const bytes =
    hex === "0"
      ? new Uint8Array()
      : Uint8Array.from(
          hex.match(/../g)!.map((pair) => Number.parseInt(pair, 16)),
        );
  const pad = text.length - text.replace(/^1+/, "").length;
  const out = new Uint8Array(pad + bytes.length);
  out.set(bytes, pad);
  return out;
}

async function btcBase58(address: string): Promise<void> {
  const raw = b58decode(address);
  if (raw.length < 5 || (raw[0] !== 0x00 && raw[0] !== 0x05)) {
    throw new Error("address");
  }
  const body = raw.slice(0, -4);
  const check = raw.slice(-4);
  const hash = await sha256(await sha256(body));
  if ([...check].some((byte, index) => byte !== hash[index])) {
    throw new Error("address");
  }
}

function bech32Polymod(values: number[]): number {
  const generator = [
    0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3,
  ];
  let chk = 1;
  for (const value of values) {
    const top = chk >> 25;
    chk = ((chk & 0x1ffffff) << 5) ^ value;
    for (let i = 0; i < 5; i += 1) {
      if ((top >> i) & 1) {
        chk ^= generator[i];
      }
    }
  }
  return chk;
}

function btcBech32(address: string): void {
  if (address.toLowerCase() !== address && address.toUpperCase() !== address) {
    throw new Error("address");
  }
  const text = address.toLowerCase();
  if (!text.startsWith("bc1")) {
    throw new Error("address");
  }
  const split = text.lastIndexOf("1");
  const hrp = text.slice(0, split);
  const data = text.slice(split + 1);
  if (hrp !== "bc" || !data || [...data].some((ch) => !BECH32.includes(ch))) {
    throw new Error("address");
  }
  const values = [...data].map((ch) => BECH32.indexOf(ch));
  const expanded = [...hrp]
    .map((ch) => ch.charCodeAt(0) >> 5)
    .concat(
      [0],
      [...hrp].map((ch) => ch.charCodeAt(0) & 31),
      values,
    );
  if (bech32Polymod(expanded) !== 1) {
    throw new Error("address");
  }
}

async function cryptoAddress(coin: string, address: string): Promise<string> {
  const text = address.trim();
  if (coin === "bitcoin") {
    if (text.toLowerCase().startsWith("bc1")) {
      btcBech32(text);
    } else {
      await btcBase58(text);
    }
    return `bitcoin:${text}`;
  }
  if (coin === "ethereum") {
    if (!/^0x[0-9a-fA-F]{40}$/.test(text)) {
      throw new Error("address");
    }
    return `ethereum:${text}`;
  }
  throw new Error("coin");
}

function gtin14(body: string): string {
  const digits = body.trim();
  if (!GTIN_BODY.test(digits)) {
    throw new Error("gtin");
  }
  let total = 0;
  const reversed = [...digits].reverse();
  reversed.forEach((ch, index) => {
    total += Number(ch) * (index % 2 === 0 ? 3 : 1);
  });
  return digits + String((10 - (total % 10)) % 10);
}

export async function buildPayload(
  kind: string,
  fields: PayloadFields,
): Promise<string> {
  if (kind === "text") {
    const text = String(fields.text ?? "");
    if (!text.trim()) {
      throw new Error("empty");
    }
    return text;
  }
  if (kind === "url" || kind === "form" || kind === "review") {
    return normalizeUrl(String(fields.url ?? ""));
  }
  if (kind === "vcard") {
    const name = String(fields.name ?? "").trim();
    if (!name) {
      throw new Error("name");
    }
    const lines = [
      "BEGIN:VCARD",
      "VERSION:3.0",
      `N:${escapeText(name)}`,
      `FN:${escapeText(name)}`,
    ];
    for (const [key, label] of [
      ["org", "ORG"],
      ["title", "TITLE"],
      ["note", "NOTE"],
    ] as const) {
      const value = String(fields[key] ?? "").trim();
      if (value) {
        lines.push(`${label}:${escapeText(value)}`);
      }
    }
    const phone = String(fields.phone ?? "").trim();
    if (phone) {
      lines.push(`TEL:${phoneE164(phone)}`);
    }
    const email = String(fields.email ?? "").trim();
    if (email) {
      if (!EMAIL.test(email)) {
        throw new Error("email");
      }
      lines.push(`EMAIL:${email}`);
    }
    const site = String(fields.site ?? "").trim();
    if (site) {
      lines.push(`URL:${normalizeUrl(site)}`);
    }
    const address = String(fields.address ?? "").trim();
    if (address) {
      lines.push(`ADR:${escapeText(address)}`);
    }
    lines.push("END:VCARD");
    return lines.join("\n");
  }
  if (kind === "wifi") {
    const ssid = String(fields.ssid ?? "");
    if (!ssid) {
      throw new Error("ssid");
    }
    const security = String(fields.security ?? "WPA");
    if (!["WPA", "WEP", "nopass"].includes(security)) {
      throw new Error("security");
    }
    const password = String(fields.password ?? "");
    if (security !== "nopass" && !password) {
      throw new Error("password");
    }
    const hidden = fields.hidden ? "true" : "false";
    return `WIFI:T:${security};S:${escapeWifi(ssid)};P:${escapeWifi(password)};H:${hidden};;`;
  }
  if (kind === "email") {
    const address = String(fields.email ?? "").trim();
    if (!EMAIL.test(address)) {
      throw new Error("email");
    }
    return `mailto:${address}?subject=${pyQuote(String(fields.subject ?? ""))}&body=${pyQuote(String(fields.body ?? ""))}`;
  }
  if (kind === "sms") {
    return `sms:${phoneE164(String(fields.phone ?? ""))}?body=${pyQuote(String(fields.body ?? ""))}`;
  }
  if (kind === "tel") {
    return `tel:${phoneE164(String(fields.phone ?? ""))}`;
  }
  if (kind === "geo") {
    const lat = Number(fields.lat);
    const lon = Number(fields.lon);
    if (
      !Number.isFinite(lat) ||
      !Number.isFinite(lon) ||
      lat < -90 ||
      lat > 90 ||
      lon < -180 ||
      lon > 180
    ) {
      throw new Error("geo");
    }
    return `geo:${lat.toFixed(6)},${lon.toFixed(6)}`;
  }
  if (kind === "event") {
    const summary = String(fields.summary ?? "").trim();
    const start = String(fields.start ?? "").trim();
    const end = String(fields.end ?? "").trim();
    if (!summary || !STAMP.test(start) || !STAMP.test(end) || end < start) {
      throw new Error("event");
    }
    const lines = [
      "BEGIN:VEVENT",
      `SUMMARY:${escapeText(summary)}`,
      `DTSTART:${start}`,
      `DTEND:${end}`,
    ];
    const location = String(fields.location ?? "").trim();
    const description = String(fields.description ?? "").trim();
    if (location) {
      lines.push(`LOCATION:${escapeText(location)}`);
    }
    if (description) {
      lines.push(`DESCRIPTION:${escapeText(description)}`);
    }
    lines.push("END:VEVENT");
    return lines.join("\n");
  }
  if (kind === "social") {
    const preset = String(fields.preset ?? "");
    const value = String(fields.value ?? "").trim();
    if (preset === "cz") {
      const lowered = value.toLowerCase();
      if (!lowered.startsWith("https://") && !lowered.startsWith("http://")) {
        throw new Error("url");
      }
      return normalizeUrl(value);
    }
    if (preset === "max" || preset === "discord") {
      return normalizeUrl(value);
    }
    if (preset === "whatsapp") {
      const digits = value.replace(/\D/g, "");
      if (digits.length < 10 || digits.length > 15) {
        throw new Error("phone");
      }
      return `https://wa.me/${digits}`;
    }
    if (preset === "viber") {
      return `viber://chat?number=${phoneE164(value)}`;
    }
    const template = SOCIAL[preset];
    if (!template || !SLUG.test(value)) {
      throw new Error("preset");
    }
    return template.replace("{value}", value);
  }
  if (kind === "crypto") {
    return cryptoAddress(
      String(fields.coin ?? ""),
      String(fields.address ?? ""),
    );
  }
  if (kind === "gs1") {
    let path = `https://id.gs1.org/01/${gtin14(String(fields.gtin ?? ""))}`;
    const batch = String(fields.batch ?? "").trim();
    const serial = String(fields.serial ?? "").trim();
    if (batch) {
      if (!GS1_PART.test(batch)) {
        throw new Error("batch");
      }
      path += `/10/${batch}`;
    }
    if (serial) {
      if (!GS1_PART.test(serial)) {
        throw new Error("serial");
      }
      path += `/21/${serial}`;
    }
    return path;
  }
  if (kind === "mark") {
    const text = String(fields.text ?? "").trim();
    if (!text) {
      throw new Error("empty");
    }
    return text;
  }
  if (kind === "payment") {
    return acceptSbp(fields, normalizeUrl);
  }
  if (kind === "gost") {
    return buildGost(fields);
  }
  throw new Error("kind");
}
