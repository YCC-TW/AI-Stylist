import { expect, it, vi } from 'vitest';
import { recommendationsApi } from './recommendations';
import { recommendationResponse, requestContext } from '../test/recommendations';

it('posts typed JSON to the recommendation endpoint and returns the backend result unchanged', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(recommendationResponse)));
  vi.stubGlobal('fetch', fetchMock);
  const signal = new AbortController().signal;
  expect(await recommendationsApi.generate(requestContext, signal)).toEqual(recommendationResponse);
  expect(fetchMock).toHaveBeenCalledWith('http://localhost:8000/api/v1/recommendations', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(requestContext), signal,
  });
});

it('performs a fresh request even when the context has not changed', async () => {
  const fetchMock = vi.fn().mockImplementation(async () => new Response(JSON.stringify(recommendationResponse)));
  vi.stubGlobal('fetch', fetchMock);
  await recommendationsApi.generate(requestContext);
  await recommendationsApi.generate(requestContext);
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('preserves backend 422 validation details', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({
    detail: [{ loc: ['body', 'limit'], msg: 'Input should be less than or equal to 10' }],
  }), { status: 422 })));
  await expect(recommendationsApi.generate(requestContext)).rejects.toThrow('limit: Input should be less than or equal to 10');
});

it('reports connection errors', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
  await expect(recommendationsApi.generate(requestContext)).rejects.toThrow('Cannot reach the wardrobe API');
});

it('reports non-JSON server errors', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('Server unavailable', { status: 503 })));
  await expect(recommendationsApi.generate(requestContext)).rejects.toThrow('Request failed (503)');
});
