import type { ClothingItem, FormalityLevel, Occasion, Season } from './clothing';

// Keep aligned with backend/app/schemas/recommendation.py.
export type OutfitType = 'separates' | 'dress';

export interface RecommendationRequest {
  occasion: Occasion;
  season: Season;
  formality_min: FormalityLevel;
  formality_max: FormalityLevel;
  limit: number;
}

export interface RecommendationScoreBreakdown {
  formality_fit: number;
  preferred_colors: number;
  disliked_colors: number;
  color_harmony: number;
  total: number;
}

export interface OutfitRecommendation {
  outfit_type: OutfitType;
  items: ClothingItem[];
  score: number;
  score_breakdown: RecommendationScoreBreakdown;
}

export interface RecommendationResponse {
  recommendations: OutfitRecommendation[];
  eligible_item_count: number;
  candidate_count: number;
  profile_applied: boolean;
}
