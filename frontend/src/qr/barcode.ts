import { provisional } from "./provisional";

const CODE39_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%";
const CODE39: Record<string, string> = {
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
  A: "wnnnnwnnw",
  B: "nnwnnwnnw",
  C: "wnwnnwnnn",
  D: "nnnnwwnnw",
  E: "wnnnwwnnn",
  F: "nnwnwwnnn",
  G: "nnnnnwwnw",
  H: "wnnnnwwnn",
  I: "nnwnnwwnn",
  J: "nnnnwwwnn",
  K: "wnnnnnnww",
  L: "nnwnnnnww",
  M: "wnwnnnnwn",
  N: "nnnnwnnww",
  O: "wnnnwnnwn",
  P: "nnwnwnnwn",
  Q: "nnnnnnwww",
  R: "wnnnnnwwn",
  S: "nnwnnnwwn",
  T: "nnnnwnwwn",
  U: "wwnnnnnnw",
  V: "nwwnnnnnw",
  W: "wwwnnnnnn",
  X: "nwnnwnnnw",
  Y: "wwnnwnnnn",
  Z: "nwwnwnnnn",
  "-": "nwnnnnwnw",
  ".": "wwnnnnwnn",
  " ": "nwwnnnwnn",
  $: "nwnwnwnnn",
  "/": "nwnwnnnwn",
  "+": "nwnnnwnwn",
  "%": "nnnwnwnwn",
  "*": "nwnnwnwnn",
};
const ITF: Record<string, string> = {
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
};
const EAN_L = [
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
];
const EAN_G = [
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
];
const EAN_R = [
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
];
const EAN_PARITY = [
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
];
const CODE128 = [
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
];

export type BarcodeResult = {
  symbology: string;
  text: string;
  check: string;
  svg: string;
};

export function barcodeSymbologies(): string[] {
  return [...provisional.barcodeSymbologies];
}

export function ean13Check(body: string): string {
  if (!/^\d{12}$/.test(body)) {
    throw new Error("ean13");
  }
  const total = [...body].reduce(
    (sum, ch, index) => sum + Number(ch) * (index % 2 === 0 ? 1 : 3),
    0,
  );
  return String((10 - (total % 10)) % 10);
}

export function ean8Check(body: string): string {
  if (!/^\d{7}$/.test(body)) {
    throw new Error("ean8");
  }
  const total = [...body].reduce(
    (sum, ch, index) => sum + Number(ch) * (index % 2 === 0 ? 3 : 1),
    0,
  );
  return String((10 - (total % 10)) % 10);
}

export function upcaCheck(body: string): string {
  if (!/^\d{11}$/.test(body)) {
    throw new Error("upca");
  }
  const total = [...body].reduce(
    (sum, ch, index) => sum + Number(ch) * (index % 2 === 0 ? 3 : 1),
    0,
  );
  return String((10 - (total % 10)) % 10);
}

export function code39Check(text: string): string {
  let total = 0;
  for (const ch of text) {
    const index = CODE39_CHARS.indexOf(ch);
    if (index < 0) {
      throw new Error("code39");
    }
    total += index;
  }
  return CODE39_CHARS[total % 43];
}

export function itfCheck(digits: string): string {
  if (!/^\d+$/.test(digits)) {
    throw new Error("itf");
  }
  const total = [...digits]
    .reverse()
    .reduce(
      (sum, ch, index) => sum + Number(ch) * (index % 2 === 0 ? 3 : 1),
      0,
    );
  return String((10 - (total % 10)) % 10);
}

export function code128Check(values: number[], start = 104): number {
  const total = values.reduce(
    (sum, value, index) => sum + (index + 1) * value,
    start,
  );
  return total % 103;
}

function svg(bits: string): string {
  const rects: string[] = [];
  let index = 0;
  while (index < bits.length) {
    if (bits[index] !== "1") {
      index += 1;
      continue;
    }
    const start = index;
    while (index < bits.length && bits[index] === "1") {
      index += 1;
    }
    rects.push(
      `<rect x="${start}" y="0" width="${index - start}" height="80"/>`,
    );
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${bits.length} 80" fill="#000000" role="img" aria-hidden="true">${rects.join("")}</svg>`;
}

function quiet(bits: string, modules = 10): string {
  return `${"0".repeat(modules)}${bits}${"0".repeat(modules)}`;
}

function eanBits(left: string, right: string): string {
  return `101${left}01010${right}101`;
}

function code39Bits(pattern: string): string {
  return (
    [...pattern]
      .map((flag, index) =>
        (index % 2 === 0 ? "1" : "0").repeat(flag === "w" ? 3 : 1),
      )
      .join("") + "0"
  );
}

function code128Bits(pattern: string): string {
  return [...pattern]
    .map((digit, index) => (index % 2 === 0 ? "1" : "0").repeat(Number(digit)))
    .join("");
}

function completeDigits(
  text: string,
  size: number,
  check: (body: string) => string,
): string {
  const digits = text.replace(/\D/g, "");
  if (digits.length === size) {
    if (digits.at(-1) !== check(digits.slice(0, -1))) {
      throw new Error("check");
    }
    return digits;
  }
  if (digits.length === size - 1) {
    return digits + check(digits);
  }
  throw new Error("digits");
}

function result(
  symbology: string,
  text: string,
  check: string,
  bits: string,
): BarcodeResult {
  return { symbology, text, check, svg: svg(bits) };
}

export function encodeBarcode(symbology: string, text: string): BarcodeResult {
  if (!barcodeSymbologies().includes(symbology)) {
    throw new Error("symbology");
  }
  if (symbology === "ean13") {
    const full = completeDigits(text, 13, ean13Check);
    const parity = EAN_PARITY[Number(full[0])];
    const left = [...parity]
      .map(
        (flag, index) =>
          (flag === "L" ? EAN_L : EAN_G)[Number(full[index + 1])],
      )
      .join("");
    const right = full
      .slice(7)
      .split("")
      .map((ch) => EAN_R[Number(ch)])
      .join("");
    return result(
      symbology,
      full,
      full.at(-1) ?? "",
      quiet(eanBits(left, right)),
    );
  }
  if (symbology === "ean8") {
    const full = completeDigits(text, 8, ean8Check);
    const left = full
      .slice(0, 4)
      .split("")
      .map((ch) => EAN_L[Number(ch)])
      .join("");
    const right = full
      .slice(4)
      .split("")
      .map((ch) => EAN_R[Number(ch)])
      .join("");
    return result(
      symbology,
      full,
      full.at(-1) ?? "",
      quiet(eanBits(left, right)),
    );
  }
  if (symbology === "upca") {
    const full = completeDigits(text, 12, upcaCheck);
    const left = full
      .slice(0, 6)
      .split("")
      .map((ch) => EAN_L[Number(ch)])
      .join("");
    const right = full
      .slice(6)
      .split("")
      .map((ch) => EAN_R[Number(ch)])
      .join("");
    return result(
      symbology,
      full,
      full.at(-1) ?? "",
      quiet(eanBits(left, right)),
    );
  }
  if (symbology === "code128") {
    const raw = text.trim();
    if (
      !raw ||
      [...raw].some((ch) => ch.charCodeAt(0) < 32 || ch.charCodeAt(0) > 126)
    ) {
      throw new Error("code128");
    }
    const values = [...raw].map((ch) => ch.charCodeAt(0) - 32);
    const check = code128Check(values);
    const symbols = [104, ...values, check, 106];
    const bits = symbols.map((value) => code128Bits(CODE128[value])).join("");
    return result(symbology, raw, String(check), quiet(bits));
  }
  if (symbology === "code39") {
    const raw = text.trim().toUpperCase();
    if (!raw || [...raw].some((ch) => !CODE39_CHARS.includes(ch))) {
      throw new Error("code39");
    }
    const check = code39Check(raw);
    const full = `*${raw}${check}*`;
    const bits = [...full].map((ch) => code39Bits(CODE39[ch])).join("");
    return result(symbology, raw + check, check, quiet(bits.slice(0, -1)));
  }
  let digits = text.replace(/\D/g, "");
  if (!digits) {
    throw new Error("itf");
  }
  if (digits.length % 2 === 0) {
    digits = `0${digits}`;
  }
  const check = itfCheck(digits);
  const full = digits + check;
  const bits = ["1010"];
  for (let index = 0; index < full.length; index += 2) {
    const bars = ITF[full[index]];
    const spaces = ITF[full[index + 1]];
    for (let pair = 0; pair < 5; pair += 1) {
      bits.push("1".repeat(bars[pair] === "w" ? 3 : 1));
      bits.push("0".repeat(spaces[pair] === "w" ? 3 : 1));
    }
  }
  bits.push("11101");
  return result(symbology, full, check, quiet(bits.join("")));
}
