
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "https://recoverai-api-sh9e.onrender.com"
).replace(/\/+$/, "");

const TOKEN_KEY = "recoverai_access_token";

type ApiErrorBody = {
  detail?: unknown;
  message?: string;
};

function dispatchUnauthorized(): void {
  clearAccessToken();
  window.dispatchEvent(new Event("recoverai:unauthorized"));
}

function getErrorMessage(
  body: ApiErrorBody | null,
  fallback: string,
): string {
  const detail = body?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (detail !== undefined && detail !== null) {
    return JSON.stringify(detail);
  }

  if (body?.message) {
    return body.message;
  }

  return fallback;
}

async function readErrorBody(
  response: Response,
): Promise<ApiErrorBody | null> {
  return response.json().catch(() => null);
}

export function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function saveAccessToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearAccessToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getAccessToken();
  const headers = new Headers(options.headers);

  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new Error(
      "RecoverAI API is unavailable. Check that the backend server is running.",
    );
  }

  if (response.status === 401) {
    dispatchUnauthorized();
  }

  if (!response.ok) {
    const errorBody = await readErrorBody(response);

    throw new Error(
      getErrorMessage(
        errorBody,
        `API request failed (${response.status}).`,
      ),
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export async function downloadProtectedFile(
  path: string,
): Promise<Blob> {
  const token = getAccessToken();

  if (!token) {
    throw new Error("Authentication is required.");
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });
  } catch {
    throw new Error(
      "The RecoverAI API is unavailable. PDF download could not be completed.",
    );
  }

  if (response.status === 401) {
    dispatchUnauthorized();
  }

  if (!response.ok) {
    const errorBody = await readErrorBody(response);

    throw new Error(
      getErrorMessage(
        errorBody,
        `File download failed (${response.status}).`,
      ),
    );
  }

  const blob = await response.blob();

  if (blob.size === 0) {
    throw new Error("The server returned an empty file.");
  }

  return blob;
}


