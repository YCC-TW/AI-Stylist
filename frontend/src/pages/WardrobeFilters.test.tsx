import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import { clothingItems } from '../api/clothingItems';
import { shirt, imageFile } from '../test/fixtures';
import type { ClothingItem } from '../types/clothing';
import { WardrobePage } from './WardrobePage';

vi.mock('../api/clothingItems', async importOriginal => ({
  ...await importOriginal<typeof import('../api/clothingItems')>(),
  clothingItems: { list: vi.fn(), get: vi.fn(), create: vi.fn(), update: vi.fn(), replaceImage: vi.fn(), remove: vi.fn() },
}));
const jeans: ClothingItem = { ...shirt, id: 2, name: 'Black Jeans', category: 'bottom', primary_color: 'black' };
beforeEach(() => {
  vi.mocked(clothingItems.list).mockReset().mockResolvedValue([shirt, jeans]);
  vi.mocked(clothingItems.get).mockResolvedValue(shirt);
});

async function start() {
  const user = userEvent.setup();
  render(<WardrobePage />);
  await screen.findByRole('button', { name: `View ${shirt.name}` });
  return user;
}

it('renders all query controls and applies selected filters', async () => {
  const user = await start();
  for (const name of ['Search wardrobe', 'Category', 'Color', 'Season', 'Occasion', 'Minimum formality', 'Maximum formality', 'Sort by', 'Sort direction']) {
    expect(screen.getByLabelText(name)).toBeInTheDocument();
  }
  await user.type(screen.getByLabelText('Search wardrobe'), '  shirt  ');
  await user.selectOptions(screen.getByLabelText('Category'), 'top');
  await user.selectOptions(screen.getByLabelText('Color'), 'white');
  await user.selectOptions(screen.getByLabelText('Season'), 'winter');
  await user.selectOptions(screen.getByLabelText('Occasion'), 'work');
  await user.selectOptions(screen.getByLabelText('Minimum formality'), '3');
  await user.selectOptions(screen.getByLabelText('Maximum formality'), '5');
  await user.selectOptions(screen.getByLabelText('Sort by'), 'name');
  await user.selectOptions(screen.getByLabelText('Sort direction'), 'asc');
  expect(clothingItems.list).toHaveBeenCalledTimes(1);
  vi.mocked(clothingItems.list).mockResolvedValue([shirt]);
  await user.click(screen.getByRole('button', { name: 'Apply' }));
  await screen.findByRole('button', { name: `View ${shirt.name}` });
  expect(clothingItems.list).toHaveBeenLastCalledWith({ q: 'shirt', category: 'top', color: 'white',
    season: 'winter', occasion: 'work', formality_min: 3, formality_max: 5, sort_by: 'name', sort_order: 'asc' });
  expect(screen.queryByRole('button', { name: `View ${jeans.name}` })).not.toBeInTheDocument();
  vi.mocked(clothingItems.list).mockResolvedValue([shirt, jeans]);
  await user.click(screen.getByRole('button', { name: 'Clear Filters' }));
  expect(await screen.findByRole('button', { name: `View ${jeans.name}` })).toBeInTheDocument();
  expect(screen.getByLabelText('Search wardrobe')).toHaveValue('');
  for (const name of ['Category', 'Color', 'Season', 'Occasion', 'Minimum formality', 'Maximum formality']) expect(screen.getByLabelText(name)).toHaveValue('');
  expect(screen.getByLabelText('Sort by')).toHaveValue('created_at');
  expect(screen.getByLabelText('Sort direction')).toHaveValue('desc');
  expect(clothingItems.list).toHaveBeenLastCalledWith({});
});

it.each([false, true])('distinguishes no matches from an empty wardrobe (empty=%s)', async empty => {
  const user = await start();
  vi.mocked(clothingItems.list).mockResolvedValueOnce([]).mockResolvedValueOnce(empty ? [] : [shirt]);
  await user.type(screen.getByLabelText('Search wardrobe'), 'missing');
  await user.click(screen.getByRole('button', { name: 'Apply' }));
  expect(await screen.findByText(empty ? 'Your wardrobe is empty.' : 'No clothing matches the current filters.')).toBeInTheDocument();
  if (!empty) {
    await user.click(screen.getByRole('button', { name: 'Show all clothing' }));
    expect(await screen.findByRole('button', { name: `View ${shirt.name}` })).toBeInTheDocument();
    expect(screen.getByLabelText('Search wardrobe')).toHaveValue('');
  }
});

it('validates a reversed range without making a request', async () => {
  const user = await start();
  await user.selectOptions(screen.getByLabelText('Minimum formality'), '5');
  await user.selectOptions(screen.getByLabelText('Maximum formality'), '2');
  await user.click(screen.getByRole('button', { name: 'Apply' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Minimum formality');
  expect(clothingItems.list).toHaveBeenCalledTimes(1);
});

it('keeps API errors visible instead of showing no results', async () => {
  const user = await start();
  vi.mocked(clothingItems.list).mockRejectedValueOnce(new Error('List failed'));
  await user.selectOptions(screen.getByLabelText('Category'), 'top');
  await user.click(screen.getByRole('button', { name: 'Apply' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('List failed');
  expect(screen.queryByText('No clothing matches the current filters.')).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: `View ${shirt.name}` })).not.toBeInTheDocument();
});

it('ignores an obsolete response after filters change', async () => {
  const user = await start();
  let resolveOld!: (items: ClothingItem[]) => void;
  vi.mocked(clothingItems.list).mockReturnValueOnce(new Promise(resolve => { resolveOld = resolve; }));
  await user.selectOptions(screen.getByLabelText('Category'), 'top');
  await user.click(screen.getByRole('button', { name: 'Apply' }));
  vi.mocked(clothingItems.list).mockResolvedValueOnce([jeans]);
  await user.selectOptions(screen.getByLabelText('Category'), 'bottom');
  await user.click(screen.getByRole('button', { name: 'Apply' }));
  await screen.findByRole('button', { name: `View ${jeans.name}` });
  await act(async () => { resolveOld([shirt]); });
  expect(screen.queryByRole('button', { name: `View ${shirt.name}` })).not.toBeInTheDocument();
});

it.each(['edit', 'delete', 'image', 'create'] as const)('refetches current filters after %s', async operation => {
  const user = await start();
  vi.mocked(clothingItems.list).mockResolvedValue([shirt]);
  await user.selectOptions(screen.getByLabelText('Category'), 'top');
  await user.click(screen.getByRole('button', { name: 'Apply' }));
  await screen.findByRole('button', { name: `View ${shirt.name}` });
  if (operation === 'create') {
    await user.click(screen.getByRole('button', { name: /Add Clothing/ }));
    await user.type(screen.getByLabelText('Name *'), 'New bottom');
    await user.selectOptions(screen.getByLabelText('Category *'), 'bottom');
    await user.selectOptions(screen.getByLabelText('Primary color *'), 'black');
    await user.selectOptions(screen.getByLabelText('Formality *'), '2');
    await user.click(screen.getByLabelText('Winter'));
    await user.click(screen.getByLabelText('Casual'));
    await user.upload(screen.getByLabelText('Image *'), imageFile());
    vi.mocked(clothingItems.create).mockResolvedValue(jeans);
    fireEvent.submit(screen.getByRole('button', { name: 'Save Clothing' }).closest('form')!);
  } else {
    await user.click(screen.getByRole('button', { name: `View ${shirt.name}` }));
    await screen.findByRole('heading', { name: shirt.name });
    if (operation === 'edit') {
      await user.click(screen.getByRole('button', { name: 'Edit' }));
      await user.selectOptions(screen.getByLabelText('Category *'), 'bottom');
      vi.mocked(clothingItems.update).mockResolvedValue({ ...shirt, category: 'bottom' });
      vi.mocked(clothingItems.list).mockResolvedValueOnce([]).mockResolvedValueOnce([jeans]);
      await user.click(screen.getByRole('button', { name: 'Save Clothing' }));
      await screen.findByRole('heading', { name: shirt.name });
      await user.click(screen.getByRole('button', { name: /Back to Wardrobe/ }));
    } else if (operation === 'delete') {
      vi.mocked(clothingItems.remove).mockResolvedValue(undefined);
      vi.mocked(clothingItems.list).mockResolvedValueOnce([]).mockResolvedValueOnce([jeans]);
      await user.click(screen.getByRole('button', { name: 'Delete' }));
      await user.click(screen.getByRole('button', { name: 'Confirm Delete' }));
    } else {
      vi.mocked(clothingItems.replaceImage).mockResolvedValue({ ...shirt, updated_at: '2026-09-24' });
      await user.click(screen.getByRole('button', { name: 'Replace Image' }));
      await user.upload(screen.getByLabelText('New image *'), imageFile());
      fireEvent.submit(screen.getByRole('button', { name: 'Save Image' }).closest('form')!);
      await screen.findByText('Image replaced.');
      await user.click(screen.getByRole('button', { name: /Back to Wardrobe/ }));
    }
  }
  await waitFor(() => expect(clothingItems.list).toHaveBeenNthCalledWith(3, expect.objectContaining({ category: 'top' })));
  if (operation === 'edit' || operation === 'delete') {
    expect(await screen.findByText('No clothing matches the current filters.')).toBeInTheDocument();
  } else {
    expect(await screen.findByRole('button', { name: `View ${shirt.name}` })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: `View ${jeans.name}` })).not.toBeInTheDocument();
  }
  expect(screen.getByLabelText('Category')).toHaveValue('top');
});
