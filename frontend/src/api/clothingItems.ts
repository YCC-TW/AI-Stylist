import type { ClothingCreateMetadata, ClothingItem, ClothingQuery, ClothingUpdateMetadata } from '../types/clothing';

import { baseUrl, request } from './client';
export { errorMessage } from './client';
const collection = '/api/v1/clothing-items';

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
