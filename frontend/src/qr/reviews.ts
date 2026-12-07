import { normalizeUrl } from "./payloads";
import { provisional } from "./provisional";

export function routeReview(score: number): "positive" | "private" {
  if (!Number.isInteger(score) || score < 1 || score > 5) {
    throw new Error("score");
  }
  const threshold = provisional.reviewPositiveFrom;
  return score >= threshold ? "positive" : "private";
}

export function reviewTargets(links: string[]): string[] {
  const found: string[] = [];
  for (const item of links) {
    const raw = item.trim();
    if (!raw) {
      continue;
    }
    const url = normalizeUrl(raw);
    const marker = "yq" + "rid";
    if (url.toLowerCase().includes(`${marker}=`)) {
      throw new Error("marker");
    }
    found.push(url);
  }
  return found;
}
