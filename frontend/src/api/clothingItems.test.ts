import { beforeEach, describe, expect, it, vi } from 'vitest';
import { clothingItems, imageUrl } from './clothingItems';
import { shirt, imageFile } from '../test/fixtures';

const fetchMock = vi.fn();
beforeEach(() => { vi.stubGlobal('fetch', fetchMock); fetchMock.mockReset(); });

describe('HTTP API integration', () => {
  it('safely encodes all active query parameters without blank filters', async () => {
    fetchMock.mockImplementation(() => Promise.resolve(Response.json([])));
    await clothingItems.list({ q: '  shirt & blue+white  ', category: 'top', color: 'blue',
      season: 'winter', occasion: 'work', formality_min: 2, formality_max: 4,
      sort_by: 'name', sort_order: 'asc' });
    const url = new URL(fetchMock.mock.calls[0][0]);
    expect(Object.fromEntries(url.searchParams)).toEqual({ q: 'shirt & blue+white',
      category: 'top', color: 'blue', season: 'winter', occasion: 'work',
      formality_min: '2', formality_max: '4', sort_by: 'name', sort_order: 'asc' });
    await clothingItems.list({ q: '  ', category: undefined });
    expect(fetchMock.mock.calls[1][0]).toBe('http://localhost:8000/api/v1/clothing-items');
  });
  it('lists and retrieves from the existing endpoints', async () => {
    fetchMock.mockResolvedValueOnce(Response.json([shirt])).mockResolvedValueOnce(Response.json(shirt));
    expect(await clothingItems.list()).toEqual([shirt]);
    expect(await clothingItems.get(1)).toEqual(shirt);
    expect(fetchMock.mock.calls.map(call => call[0])).toEqual([
      'http://localhost:8000/api/v1/clothing-items', 'http://localhost:8000/api/v1/clothing-items/1',
    ]);
  });

  it('creates multipart metadata and image with browser-managed headers', async () => {
    fetchMock.mockResolvedValue(Response.json(shirt, { status: 201 }));
    const metadata = { name: shirt.name, category: shirt.category, subcategory: null,
      primary_color: shirt.primary_color, secondary_color: null, formality_level: shirt.formality_level,
      seasons: shirt.seasons, occasions: shirt.occasions, notes: null };
    const image = imageFile();
    await clothingItems.create(metadata, image);
    const options = fetchMock.mock.calls[0][1];
    expect(options.method).toBe('POST');
    expect(options.headers).toBeUndefined();
    expect(options.body.get('metadata')).toBe(JSON.stringify(metadata));
    expect(options.body.get('image')).toEqual(image);
  });

  it('PATCH preserves explicit null and complete association sets', async () => {
    fetchMock.mockResolvedValue(Response.json(shirt));
    const metadata = { notes: null, seasons: ['winter' as const] };
    await clothingItems.update(1, metadata);
    expect(fetchMock).toHaveBeenCalledWith('http://localhost:8000/api/v1/clothing-items/1', {
      method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(metadata),
    });
  });

  it('replaces with only multipart image and changes the cache key', async () => {
    const updated = { ...shirt, updated_at: '2026-09-12T12:01:00' };
    fetchMock.mockResolvedValue(Response.json(updated));
    await clothingItems.replaceImage(1, imageFile());
    const options = fetchMock.mock.calls[0][1];
    expect(fetchMock.mock.calls[0][0]).toBe('http://localhost:8000/api/v1/clothing-items/1/image');
    expect(options.method).toBe('PUT');
    expect(options.headers).toBeUndefined();
    expect([...options.body.keys()]).toEqual(['image']);
    expect(imageUrl(updated)).not.toBe(imageUrl(shirt));
    expect(new URL(imageUrl(updated)).pathname).toBe(shirt.image_url);
  });

  it('handles an empty 204 delete response', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await expect(clothingItems.remove(1)).resolves.toBeUndefined();
    expect(fetchMock).toHaveBeenCalledWith('http://localhost:8000/api/v1/clothing-items/1', { method: 'DELETE' });
  });

  it.each([
    [422, { detail: [{ loc: ['body', 'seasons'], msg: 'Too short' }] }, 'seasons: Too short'],
    [413, { detail: 'Image is too large.' }, 'Image is too large.'],
    [500, {}, 'Request failed (500)'],
  ])('explains HTTP %s errors', async (status, body, message) => {
    fetchMock.mockResolvedValue(Response.json(body, { status }));
    await expect(clothingItems.list()).rejects.toThrow(message);
  });

  it('handles non-JSON errors and network failures', async () => {
    fetchMock.mockResolvedValueOnce(new Response('Internal error', { status: 500 }));
    await expect(clothingItems.list()).rejects.toThrow('Request failed (500)');
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'));
    await expect(clothingItems.list()).rejects.toThrow('Cannot reach the wardrobe API');
  });
});
