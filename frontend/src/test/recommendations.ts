import type { ClothingItem } from '../types/clothing';
import type { OutfitRecommendation, RecommendationRequest, RecommendationResponse } from '../types/recommendation';
import { shirt } from './fixtures';

function item(id: number, name: string, category: ClothingItem['category'], primary_color: ClothingItem['primary_color']): ClothingItem {
  return { ...shirt, id, name, category, primary_color, secondary_color: null, seasons: ['fall'],
    image_url: `/api/v1/clothing-items/${id}/image` };
}

export const requestContext: RecommendationRequest = {
  occasion: 'interview', season: 'fall', formality_min: 3, formality_max: 4, limit: 3,
};
const shoes = item(3, 'Brown loafers', 'footwear', 'brown');
export const separates: OutfitRecommendation = {
  outfit_type: 'separates', items: [item(1, shirt.name, 'top', 'white'), item(2, 'Navy trousers', 'bottom', 'navy'), shoes],
  score: 11.5, score_breakdown: { formality_fit: 5.5, preferred_colors: 4, disliked_colors: 0, color_harmony: 2, total: 11.5 },
};
export const dress: OutfitRecommendation = {
  outfit_type: 'dress', items: [item(4, 'Orange dress', 'dress', 'orange'), shoes],
  score: 3.5, score_breakdown: { formality_fit: 5.5, preferred_colors: 0, disliked_colors: -3, color_harmony: 1, total: 3.5 },
};
export const recommendationResponse: RecommendationResponse = {
  recommendations: [separates, dress], eligible_item_count: 4, candidate_count: 2, profile_applied: true,
};
