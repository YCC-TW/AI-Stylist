import { request } from './client';
import type { AIRecommendationRequest, AIRecommendationResponse } from '../types/aiRecommendation';

export const aiRecommendationsApi = {
  generate: (context: AIRecommendationRequest, signal?: AbortSignal) =>
    request<AIRecommendationResponse>('/api/v1/ai/recommendations', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(context), ...(signal ? { signal } : {}),
    }),
};
