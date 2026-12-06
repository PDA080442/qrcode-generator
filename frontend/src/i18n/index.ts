import { en } from "./dictionaries/en";
import { ru } from "./dictionaries/ru";

export type Locale = "ru" | "en";
export const DEFAULT_LOCALE: Locale = "ru";

type Branch = string | { [key: string]: Branch };

function flatten(
  dictionary: { [key: string]: Branch },
  prefix = "",
): Record<string, string> {
  const result: Record<string, string> = {};
  for (const [key, value] of Object.entries(dictionary)) {
    const next = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") {
      result[next] = value;
    } else {
      Object.assign(result, flatten(value, next));
    }
  }
  return result;
}

export const TABLES: Record<Locale, Record<string, string>> = {
  ru: flatten(ru),
  en: flatten(en),
};

export function translate(locale: Locale, key: string): string {
  return TABLES[locale][key] ?? TABLES.ru[key] ?? key;
}
