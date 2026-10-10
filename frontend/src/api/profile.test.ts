import { expect, it, vi } from 'vitest';
import { profileApi } from './profile';
import { emptyProfile } from '../types/profile';

it('fetches the singleton without an ID and returns null only for 404', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'No profile' }), { status: 404 }));
  vi.stubGlobal('fetch', fetchMock);
  expect(await profileApi.get()).toBeNull();
  expect(fetchMock).toHaveBeenCalledWith('http://localhost:8000/api/v1/profile', undefined);
  fetchMock.mockResolvedValue(new Response(JSON.stringify({ detail: 'Database unavailable' }), { status: 500 }));
  await expect(profileApi.get()).rejects.toThrow('Database unavailable');
});

it('sends complete JSON using PUT and returns the saved response', async () => {
  const saved = { ...emptyProfile(), created_at: 'now', updated_at: 'now' };
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(saved)));
  vi.stubGlobal('fetch', fetchMock);
  expect(await profileApi.save(emptyProfile())).toEqual(saved);
  expect(fetchMock).toHaveBeenCalledWith('http://localhost:8000/api/v1/profile', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(emptyProfile()),
  });
});

it('displays backend validation details and does not swallow save 404 errors', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
    detail: [{ loc: ['body'], msg: 'Colors cannot be both preferred and disliked: blue' }],
  }), { status: 422 }));
  vi.stubGlobal('fetch', fetchMock);
  await expect(profileApi.save(emptyProfile())).rejects.toThrow('Colors cannot be both preferred and disliked: blue');
  fetchMock.mockResolvedValue(new Response('{}', { status: 404 }));
  await expect(profileApi.save(emptyProfile())).rejects.toThrow('Request failed (404)');
});

it('handles connection failures without treating them as a missing profile', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
  await expect(profileApi.get()).rejects.toThrow('Cannot reach the wardrobe API');
});
