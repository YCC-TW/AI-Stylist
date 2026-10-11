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
export interface AIRecommendationResponse {
  interpretation: AIRequestInterpretation;
  context: RecommendationRequest;
  result: RecommendationResponse;
}
