import type { ClothingItem } from '../types/clothing';

export const shirt: ClothingItem = {
  id: 1, name: 'White Oxford Shirt', category: 'top', subcategory: 'dress_shirt',
  primary_color: 'white', secondary_color: 'blue', formality_level: 4,
  seasons: ['spring', 'summer'], occasions: ['work', 'interview'], notes: 'For work',
  image_url: '/api/v1/clothing-items/1/image', image_original_name: 'shirt.png',
  image_mime_type: 'image/png', image_size_bytes: 100,
  created_at: '2026-09-12T12:00:00', updated_at: '2026-09-12T12:00:00',
};

export const imageFile = () => new File(['sample'], 'shirt.png', { type: 'image/png' });
