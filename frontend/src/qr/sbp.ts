import { provisional } from "./provisional";

const REQUISITE = new Set([
  "name",
  "personalacc",
  "personalAcc",
  "bankname",
  "bankName",
  "bic",
  "bik",
  "correspacc",
  "correspAcc",
  "sum",
  "purpose",
  "payeeinn",
  "payeeInn",
  "inn",
  "kpp",
  "cbc",
  "kbk",
  "oktmo",
]);

/** There is no generator. This is the prohibited path. */
export function sbpFromRequisites(fields: Record<string, string>): string {
  void fields;
  throw new Error("sbp-requisites");
}

export function acceptSbp(
  fields: Record<string, string | boolean>,
  normalize: (raw: string) => string,
): string {
  for (const [key, value] of Object.entries(fields)) {
    if (REQUISITE.has(key) && String(value ?? "").trim()) {
      throw new Error("sbp-requisites");
    }
  }
  const raw = String(fields.url ?? "").trim();
  if (
    raw.toUpperCase().includes("ST0001") ||
    raw.toUpperCase().includes("PERSONALACC=")
  ) {
    throw new Error("sbp-requisites");
  }
  const url = normalize(raw);
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    throw new Error("payment");
  }
  const host = provisional.paymentHost;
  if (
    parsed.username ||
    parsed.protocol !== "https:" ||
    parsed.hostname !== host ||
    parsed.pathname === "/" ||
    parsed.pathname === ""
  ) {
    throw new Error("payment");
  }
  return url;
}
