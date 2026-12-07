export type Session = {
  authenticated: boolean;
  email?: string;
  publicSignup: boolean;
  staff?: boolean;
};

export function csrfToken(): string {
  const row = document.cookie
    .split("; ")
    .find((part) => part.startsWith("csrftoken="));
  return row ? decodeURIComponent(row.slice("csrftoken=".length)) : "";
}

export async function api(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const headers = new Headers(init.headers);
  if (
    init.body &&
    !(init.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }
  const token = csrfToken();
  if (token) {
    headers.set("X-CSRFToken", token);
  }
  return fetch(path, { credentials: "same-origin", ...init, headers });
}

export async function loadSession(): Promise<Session> {
  const response = await api("/api/v1/auth/session");
  if (!response.ok) {
    return { authenticated: false, publicSignup: false };
  }
  return (await response.json()) as Session;
}
