// Keep these values aligned with backend/app/models/enums.py.
export const categories = ['top', 'bottom', 'dress', 'outerwear', 'footwear', 'accessory'] as const;
export const colors = ['black', 'white', 'gray', 'beige', 'brown', 'navy', 'blue', 'green', 'red', 'orange', 'yellow', 'purple', 'pink', 'multicolor'] as const;
export const seasons = ['spring', 'summer', 'fall', 'winter'] as const;
export const occasions = ['casual', 'school', 'work', 'interview', 'date', 'dinner', 'formal_event', 'exercise'] as const;
export const formalityLabels = {
  1: 'Very casual', 2: 'Casual', 3: 'Smart casual', 4: 'Business formal', 5: 'Formal',
} as const;

export type ClothingCategory = typeof categories[number];
export type ClothingColor = typeof colors[number];
export type Season = typeof seasons[number];
export type Occasion = typeof occasions[number];
export type FormalityLevel = keyof typeof formalityLabels;

export interface ClothingMetadata {
  name: string;
  category: ClothingCategory;
  subcategory: string | null;
  primary_color: ClothingColor;
  secondary_color: ClothingColor | null;
  formality_level: FormalityLevel;
  seasons: Season[];
  occasions: Occasion[];
  notes: string | null;
}

export type ClothingCreateMetadata = ClothingMetadata;
export type ClothingUpdateMetadata = Partial<ClothingMetadata>;

export interface ClothingQuery {
  q?: string;
  category?: ClothingCategory;
  color?: ClothingColor;
  season?: Season;
  occasion?: Occasion;
  formality_min?: FormalityLevel;
  formality_max?: FormalityLevel;
  sort_by?: 'name' | 'created_at' | 'updated_at' | 'formality_level';
  sort_order?: 'asc' | 'desc';
}

export interface ClothingItem extends ClothingMetadata {
  id: number;
  image_url: string;
  image_original_name: string;
  image_mime_type: string;
  image_size_bytes: number;
  created_at: string;
  updated_at: string;
}

export function label(value: string): string {
  const text = value.replaceAll('_', ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}
