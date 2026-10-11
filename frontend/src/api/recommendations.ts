import { request } from './client';
import type { RecommendationRequest, RecommendationResponse } from '../types/recommendation';

export const recommendationsApi = {
  generate: (context: RecommendationRequest, signal?: AbortSignal) =>
    request<RecommendationResponse>('/api/v1/recommendations', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(context), ...(signal ? { signal } : {}),
    }),
};
