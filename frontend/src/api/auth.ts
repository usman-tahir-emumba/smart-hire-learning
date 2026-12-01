import { requestJson } from "./http";
import type { AccessTokenResponse, Account } from "./types";

export function requestAccessToken(email: string, password: string): Promise<AccessTokenResponse> {
  const form = new URLSearchParams({ username: email, password });
  return requestJson<AccessTokenResponse>({
    method: "POST",
    path: "/auth/token",
    body: form.toString(),
    contentType: "application/x-www-form-urlencoded",
    authenticated: false,
  });
}

export function fetchCurrentAccount(): Promise<Account> {
  return requestJson<Account>({ method: "GET", path: "/auth/me" });
}
