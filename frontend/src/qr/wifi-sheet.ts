import { provisional } from "./provisional";

export type WifiFormat = "a5" | "a6";

export type WifiSheet = {
  widthMm: number;
  heightMm: number;
  marginMm: number;
  textMm: number;
  qrSideMm: number;
};

export function wifiSheet(format: WifiFormat): WifiSheet {
  const page = provisional.wifiSheets[format];
  const qrSideMm = Math.min(
    page.widthMm - page.marginMm * 2,
    page.heightMm - page.marginMm * 2 - page.textMm,
  );
  return { ...page, qrSideMm };
}

export function wifiCardFits(format: WifiFormat): boolean {
  const sheet = wifiSheet(format);
  return (
    sheet.qrSideMm >= 40 &&
    sheet.qrSideMm + sheet.textMm + sheet.marginMm * 2 <=
      sheet.heightMm + 0.01 &&
    sheet.qrSideMm + sheet.marginMm * 2 <= sheet.widthMm + 0.01
  );
}
