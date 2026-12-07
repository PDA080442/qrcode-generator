/** GOST R 56042-2014, service block ST00012 (UTF-8). Mirrors the Python checker. */

const WEIGHTS = [
  7, 1, 3, 7, 1, 3, 7, 1, 3, 7, 1, 3, 7, 1, 3, 7, 1, 3, 7, 1, 3, 7, 1,
];
const INN10 = [2, 4, 10, 3, 5, 9, 4, 6, 8];
const INN12A = [7, 2, 4, 10, 3, 5, 9, 4, 6, 8];
const INN12B = [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8];
const KPP = /^\d{4}[\dA-Z]{2}\d{3}$/;

export const GOST_ORDER = [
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
] as const;

const REQUIRED = new Set(GOST_ORDER.slice(0, 7));
const LIMITS: Record<string, number> = {
  Name: 160,
  PersonalAcc: 20,
  BankName: 45,
  BIC: 9,
  CorrespAcc: 20,
  Sum: 18,
  Purpose: 210,
  PayeeINN: 12,
  KPP: 9,
  CBC: 20,
  OKTMO: 11,
};
const ALIASES: Record<string, string> = {
  name: "Name",
  personalacc: "PersonalAcc",
  personalAcc: "PersonalAcc",
  bankname: "BankName",
  bankName: "BankName",
  bic: "BIC",
  bik: "BIC",
  correspacc: "CorrespAcc",
  correspAcc: "CorrespAcc",
  sum: "Sum",
  purpose: "Purpose",
  payeeinn: "PayeeINN",
  payeeInn: "PayeeINN",
  inn: "PayeeINN",
  kpp: "KPP",
  cbc: "CBC",
  kbk: "CBC",
  oktmo: "OKTMO",
};

export type GostIssue = { code: string; field: string };

export type GostVerdict = {
  critical: GostIssue[];
  warnings: GostIssue[];
  values: Record<string, string>;
};

export function accountKeyOk(bik: string, account: string): boolean {
  if (!/^\d{9}$/.test(bik) || !/^\d{20}$/.test(account)) {
    return false;
  }
  const prefix = bik.slice(6) === "000" ? `0${bik.slice(4, 6)}` : bik.slice(6);
  const row = prefix + account;
  const total = [...row].reduce(
    (sum, digit, index) => sum + Number(digit) * WEIGHTS[index],
    0,
  );
  return total % 10 === 0;
}

export function innOk(value: string): boolean {
  if (/^\d{10}$/.test(value)) {
    const check = INN10.reduce(
      (sum, weight, index) => sum + Number(value[index]) * weight,
      0,
    );
    return (check % 11) % 10 === Number(value[9]);
  }
  if (/^\d{12}$/.test(value)) {
    const first = INN12A.reduce(
      (sum, weight, index) => sum + Number(value[index]) * weight,
      0,
    );
    const second = INN12B.reduce(
      (sum, weight, index) => sum + Number(value[index]) * weight,
      0,
    );
    return (
      (first % 11) % 10 === Number(value[10]) &&
      (second % 11) % 10 === Number(value[11])
    );
  }
  return false;
}

function clean(name: string, raw: string): string {
  if (
    name === "PersonalAcc" ||
    name === "BIC" ||
    name === "CorrespAcc" ||
    name === "Sum" ||
    name === "PayeeINN" ||
    name === "CBC" ||
    name === "OKTMO"
  ) {
    return raw.replace(/\D/g, "");
  }
  if (name === "KPP") {
    return raw.toUpperCase().replace(/[^0-9A-Z]/g, "");
  }
  return raw.trim();
}

export function validateGost(
  fields: Record<string, string | boolean>,
): GostVerdict {
  const values: Record<string, string> = {};
  const rawSum = String(fields.sum ?? fields.Sum ?? "");
  for (const [key, value] of Object.entries(fields)) {
    const name =
      ALIASES[key] ??
      (GOST_ORDER.includes(key as (typeof GOST_ORDER)[number]) ? key : "");
    if (!name || values[name] !== undefined) {
      continue;
    }
    values[name] = clean(name, String(value ?? ""));
  }
  const critical: GostIssue[] = [];
  const warnings: GostIssue[] = [];
  const add = (code: string, field: string, warning = false) => {
    (warning ? warnings : critical).push({ code, field });
  };
  for (const name of GOST_ORDER) {
    const value = values[name] ?? "";
    if (/[|\r\n]/.test(value)) {
      add("separator", name);
    }
    if (value.length > LIMITS[name]) {
      add("length", name);
    }
  }
  for (const name of REQUIRED) {
    if (!values[name]) {
      add("required", name);
    }
  }
  const bik = values.BIC ?? "";
  if (bik && !/^\d{9}$/.test(bik)) {
    add("bik", "BIC");
  }
  for (const accountField of ["PersonalAcc", "CorrespAcc"] as const) {
    const account = values[accountField] ?? "";
    if (!account) {
      continue;
    }
    if (!/^\d{20}$/.test(account)) {
      add("account", accountField);
    } else if (/^\d{9}$/.test(bik) && !accountKeyOk(bik, account)) {
      add("key", accountField);
    }
  }
  const corresp = values.CorrespAcc ?? "";
  if (
    corresp.length === 20 &&
    !corresp.startsWith("301") &&
    !critical.some(
      (item) =>
        item.field === "CorrespAcc" &&
        (item.code === "account" || item.code === "key"),
    )
  ) {
    add("corresp-prefix", "CorrespAcc", true);
  }
  const inn = values.PayeeINN ?? "";
  if (inn && !innOk(inn)) {
    add("inn", "PayeeINN");
  }
  const kpp = values.KPP ?? "";
  if (kpp && !KPP.test(kpp)) {
    add("kpp", "KPP");
  }
  const kbk = values.CBC ?? "";
  if (kbk && !/^\d{20}$/.test(kbk)) {
    add("kbk", "CBC");
  }
  const oktmo = values.OKTMO ?? "";
  if (oktmo && !/^\d{8}$/.test(oktmo) && !/^\d{11}$/.test(oktmo)) {
    add("oktmo", "OKTMO");
  }
  const amount = values.Sum ?? "";
  if (rawSum.trim() && /[.,\- ]/.test(rawSum)) {
    add("sum", "Sum");
  } else if (amount && !/^\d+$/.test(amount)) {
    add("sum", "Sum");
  } else if (amount === "0") {
    add("sum-zero", "Sum", true);
  }
  return { critical, warnings, values };
}

export function buildGost(fields: Record<string, string | boolean>): string {
  const verdict = validateGost(fields);
  if (verdict.critical.length) {
    throw new Error(verdict.critical[0].code);
  }
  const parts = ["ST00012"];
  for (const name of GOST_ORDER) {
    const value = verdict.values[name] ?? "";
    if (REQUIRED.has(name) || value) {
      parts.push(`${name}=${value}`);
    }
  }
  return parts.join("|");
}
