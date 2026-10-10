import type { ClothingColor, Occasion } from './clothing';

export interface UserProfileWrite {
  preferred_colors: ClothingColor[];
  disliked_colors: ClothingColor[];
  common_occasions: Occasion[];
  hair_color: string | null;
  eye_color: string | null;
  style_preferences: string | null;
  design_preferences: string | null;
}

export interface UserProfileRead extends UserProfileWrite {
  created_at: string;
  updated_at: string;
}

export function emptyProfile(): UserProfileWrite {
  return {
    preferred_colors: [], disliked_colors: [], common_occasions: [],
    hair_color: null, eye_color: null, style_preferences: null, design_preferences: null,
  };
}
