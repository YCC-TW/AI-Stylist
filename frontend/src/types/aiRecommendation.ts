import type { FormalityLevel, Occasion, Season } from './clothing';
import type { RecommendationRequest, RecommendationResponse } from './recommendation';

export interface AIRecommendationRequest {
  prompt: string;
  season: Season;
  limit: number;
}
export interface AIRequestInterpretation {
  occasion: Occasion;
  formality_min: FormalityLevel;
  formality_max: FormalityLevel;
  summary: string;
}
export interface OutfitExplanation {
  rank: number;
  explanation: string;
}
export interface AIRecommendationResponse {
  interpretation: AIRequestInterpretation;
  context: RecommendationRequest;
  result: RecommendationResponse;
  // Optional for compatibility with a backend that predates Task L.
  explanation_status?: 'available' | 'unavailable' | 'not_applicable';
  explanations?: OutfitExplanation[];
}
