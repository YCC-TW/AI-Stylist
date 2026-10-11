import { expect, it, vi } from 'vitest';
import { aiRecommendationsApi } from './aiRecommendations';
import { recommendationResponse, requestContext } from '../test/recommendations';
import type { AIRecommendationResponse } from '../types/aiRecommendation';

const input = { prompt: 'Interview please', season: 'fall' as const, limit: 3 };
const output: AIRecommendationResponse = {
  interpretation: { occasion: 'interview', formality_min: 3, formality_max: 4, summary: 'Professional, not overdressed.' },
  context: requestContext, result: recommendationResponse,
};

it('posts only prompt, season, and limit to FastAPI with cancellation', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(output)));
  vi.stubGlobal('fetch', fetchMock);
  const signal = new AbortController().signal;
  expect(await aiRecommendationsApi.generate(input, signal)).toEqual(output);
  expect(fetchMock).toHaveBeenCalledWith('http://localhost:8000/api/v1/ai/recommendations', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input), signal,
  });
});

it('always requests fresh AI results', async () => {
  const fetchMock = vi.fn().mockImplementation(async () => new Response(JSON.stringify(output)));
  vi.stubGlobal('fetch', fetchMock);
  await aiRecommendationsApi.generate(input);
  await aiRecommendationsApi.generate(input);
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('preserves input-validation details', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({
    detail: [{ loc: ['body', 'prompt'], msg: 'String should have at least 1 character' }],
  }), { status: 422 })));
  await expect(aiRecommendationsApi.generate(input)).rejects.toThrow('prompt: String should have at least 1 character');
});

it('reports controlled AI unavailability', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({
    detail: 'AI interpretation is currently unavailable. Use the manual recommendation form instead.',
  }), { status: 503 })));
  await expect(aiRecommendationsApi.generate(input)).rejects.toMatchObject({ status: 503 });
});

it('reports network errors', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
  await expect(aiRecommendationsApi.generate(input)).rejects.toThrow('Cannot reach the wardrobe API');
});
