export const baseUrl = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

export class ApiError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${baseUrl}${path}`, options);
  } catch {
    throw new Error('Cannot reach the wardrobe API. Check that the backend is running and try again.');
  }
  if (!response.ok) {
    let message = `Request failed (${response.status}). Please try again.`;
    const body = await response.json().catch(() => null);
    if (typeof body?.detail === 'string') message = body.detail;
    else if (Array.isArray(body?.detail)) {
      message = body.detail.map((error: { loc?: (string | number)[]; msg?: string }) =>
        `${error.loc?.filter(part => part !== 'body').join(' / ') || 'Input'}: ${error.msg || 'Invalid value'}`,
      ).join('; ');
    }
    throw new ApiError(message, response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.';
}
