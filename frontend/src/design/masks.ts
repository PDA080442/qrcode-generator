export function digits(value: string, limit: number): string {
  return value.replace(/\D/g, "").slice(0, limit);
}

export function maskPhone(value: string): string {
  let raw = digits(value, 11);
  if (raw.startsWith("8")) {
    raw = `7${raw.slice(1)}`;
  }
  if (raw.length > 0 && !raw.startsWith("7")) {
    raw = `7${raw}`.slice(0, 11);
  }
  const rest = raw.slice(1);
  const parts = [
    rest.slice(0, 3),
    rest.slice(3, 6),
    rest.slice(6, 8),
    rest.slice(8, 10),
  ];
  if (!raw) {
    return "";
  }
  let formatted = "+7";
  if (parts[0]) {
    formatted += ` (${parts[0]}`;
  }
  if (parts[0].length === 3) {
    formatted += ")";
  }
  if (parts[1]) {
    formatted += ` ${parts[1]}`;
  }
  if (parts[2]) {
    formatted += `-${parts[2]}`;
  }
  if (parts[3]) {
    formatted += `-${parts[3]}`;
  }
  return formatted;
}

export function phoneComplete(value: string): boolean {
  return digits(maskPhone(value), 11).length === 11;
}

export function maskBik(value: string): string {
  return digits(value, 9);
}

export function bikComplete(value: string): boolean {
  return maskBik(value).length === 9;
}

export function maskAccount(value: string): string {
  return digits(value, 20).replace(/(\d{4})(?=\d)/g, "$1 ");
}

export function accountComplete(value: string): boolean {
  return digits(value, 20).length === 20;
}
