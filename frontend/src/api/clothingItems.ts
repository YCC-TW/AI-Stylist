import type { ClothingCreateMetadata, ClothingItem, ClothingQuery, ClothingUpdateMetadata } from '../types/clothing';

const baseUrl = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
const collection = '/api/v1/clothing-items';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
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
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const clothingItems = {
  list: (query: ClothingQuery = {}) => {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(query)) {
      const normalized = typeof value === 'string' ? value.trim() : value;
      if (normalized !== undefined && normalized !== '') params.set(key, String(normalized));
    }
    const suffix = params.size ? `?${params}` : '';
    return request<ClothingItem[]>(`${collection}${suffix}`);
  },
  get: (id: number) => request<ClothingItem>(`${collection}/${id}`),
  create: (metadata: ClothingCreateMetadata, image: File) => {
    const body = new FormData();
    body.append('metadata', JSON.stringify(metadata));
    body.append('image', image);
    return request<ClothingItem>(collection, { method: 'POST', body });
  },
  update: (id: number, metadata: ClothingUpdateMetadata) => request<ClothingItem>(`${collection}/${id}`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(metadata),
  }),
  replaceImage: (id: number, image: File) => {
    const body = new FormData();
    body.append('image', image);
    return request<ClothingItem>(`${collection}/${id}/image`, { method: 'PUT', body });
  },
  remove: (id: number) => request<void>(`${collection}/${id}`, { method: 'DELETE' }),
};

export function imageUrl(item: ClothingItem): string {
  const url = new URL(item.image_url, `${baseUrl}/`);
  // Replacement changes updated_at even though the image endpoint stays the same.
  url.searchParams.set('v', item.updated_at);
  return url.toString();
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.';
}
