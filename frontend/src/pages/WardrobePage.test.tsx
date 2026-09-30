import { beforeEach, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { clothingItems } from '../api/clothingItems';
import { shirt, imageFile } from '../test/fixtures';
import { WardrobePage } from './WardrobePage';

vi.mock('../api/clothingItems', async importOriginal => ({
  ...await importOriginal<typeof import('../api/clothingItems')>(),
  clothingItems: { list: vi.fn(), get: vi.fn(), create: vi.fn(), update: vi.fn(), replaceImage: vi.fn(), remove: vi.fn() },
}));

beforeEach(() => {
  vi.mocked(clothingItems.list).mockResolvedValue([shirt]);
  vi.mocked(clothingItems.get).mockResolvedValue(shirt);
});

async function openDetails() {
  const user = userEvent.setup();
  render(<WardrobePage />);
  await user.click(await screen.findByRole('button', { name: `View ${shirt.name}` }));
  await screen.findByRole('heading', { name: shirt.name });
  return user;
}

function submitFileForm(buttonName: string) {
  // user-event mocks FileList on the DOM wrapper; jsdom's native required-file
  // validation reads its internal FileList instead. Real browser tests cover it.
  fireEvent.submit(screen.getByRole('button', { name: buttonName }).closest('form')!);
}

it('renders wardrobe cards and complete details', async () => {
  const user = await openDetails();
  expect(clothingItems.get).toHaveBeenCalledWith(1);
  expect(screen.getByText('dress_shirt')).toBeInTheDocument();
  expect(screen.getByText('Spring, Summer')).toBeInTheDocument();
  expect(screen.getByText('Work, Interview')).toBeInTheDocument();
  expect(screen.getByText('4 - Business formal')).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: /Back to Wardrobe/ }));
  expect(screen.getByRole('img', { name: shirt.name })).toBeInTheDocument();
  expect(screen.getByText('Top · White')).toBeInTheDocument();
});

it('shows a loading message while the list is pending', () => {
  vi.mocked(clothingItems.list).mockReturnValue(new Promise(() => {}));
  render(<WardrobePage />);
  expect(screen.getByRole('status')).toHaveTextContent('Loading wardrobe');
  expect(screen.getByRole('button', { name: /Add Clothing/ })).toBeDisabled();
});

it('shows the empty wardrobe', async () => {
  vi.mocked(clothingItems.list).mockResolvedValue([]);
  render(<WardrobePage />);
  expect(await screen.findByText('Your wardrobe is empty.')).toBeInTheDocument();
});

it('shows load failures and supports retry', async () => {
  vi.mocked(clothingItems.list).mockRejectedValueOnce(new Error('Backend unavailable'));
  const user = userEvent.setup();
  render(<WardrobePage />);
  expect(await screen.findByRole('alert')).toHaveTextContent('Backend unavailable');
  await user.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('button', { name: `View ${shirt.name}` })).toBeInTheDocument();
});

async function fillCreateForm() {
  vi.mocked(clothingItems.list).mockResolvedValue([]);
  const user = userEvent.setup();
  render(<WardrobePage />);
  await screen.findByText('Your wardrobe is empty.');
  await user.click(screen.getByRole('button', { name: /Add Clothing/ }));
  await user.upload(screen.getByLabelText('Image *'), imageFile());
  await user.type(screen.getByLabelText('Name *'), '  White Oxford Shirt  ');
  await user.selectOptions(screen.getByLabelText('Category *'), 'top');
  await user.selectOptions(screen.getByLabelText('Primary color *'), 'white');
  await user.selectOptions(screen.getByLabelText('Formality *'), '4');
  await user.click(screen.getByLabelText('Spring'));
  await user.click(screen.getByLabelText('Work'));
  return user;
}

it('constructs metadata and adds the new card after successful creation', async () => {
  vi.mocked(clothingItems.create).mockResolvedValue(shirt);
  await fillCreateForm();
  vi.mocked(clothingItems.list).mockResolvedValue([shirt]);
  submitFileForm('Save Clothing');
  expect(await screen.findByRole('button', { name: `View ${shirt.name}` })).toBeInTheDocument();
  expect(clothingItems.create).toHaveBeenCalledWith({
    name: shirt.name, category: 'top', subcategory: null, primary_color: 'white', secondary_color: null,
    formality_level: 4, seasons: ['spring'], occasions: ['work'], notes: null,
  }, expect.any(File));
});

it('keeps form values after creation failure', async () => {
  vi.mocked(clothingItems.create).mockRejectedValueOnce(new Error('Invalid image'));
  await fillCreateForm();
  submitFileForm('Save Clothing');
  expect(await screen.findByRole('alert')).toHaveTextContent('Invalid image');
  expect(screen.getByLabelText('Name *')).toHaveValue('  White Oxford Shirt  ');
});

it('edits metadata, clears optional fields, replaces complete sets, and updates the card', async () => {
  const updated = { ...shirt, name: 'Updated Shirt', subcategory: null, secondary_color: null, notes: null,
    seasons: ['winter'] as typeof shirt.seasons, occasions: ['dinner'] as typeof shirt.occasions };
  vi.mocked(clothingItems.update).mockResolvedValue(updated);
  const user = await openDetails();
  await user.click(screen.getByRole('button', { name: 'Edit' }));
  await user.clear(screen.getByLabelText('Name *'));
  await user.type(screen.getByLabelText('Name *'), updated.name);
  await user.clear(screen.getByLabelText('Subcategory'));
  await user.clear(screen.getByLabelText('Notes'));
  await user.selectOptions(screen.getByLabelText('Secondary color'), '');
  for (const season of ['Spring', 'Summer', 'Winter']) await user.click(screen.getByLabelText(season));
  for (const occasion of ['Work', 'Interview', 'Dinner']) await user.click(screen.getByLabelText(occasion));
  vi.mocked(clothingItems.list).mockResolvedValue([updated]);
  await user.click(screen.getByRole('button', { name: 'Save Clothing' }));
  expect(await screen.findByRole('heading', { name: updated.name })).toBeInTheDocument();
  expect(vi.mocked(clothingItems.update).mock.calls[0][1]).toEqual({ name: updated.name, category: 'top', subcategory: null,
    primary_color: 'white', secondary_color: null, formality_level: 4,
    seasons: ['winter'], occasions: ['dinner'], notes: null });
  await user.click(screen.getByRole('button', { name: /Back to Wardrobe/ }));
  expect(screen.getByRole('button', { name: `View ${updated.name}` })).toBeInTheDocument();
});

it('replaces the displayed image without reloading', async () => {
  vi.mocked(clothingItems.replaceImage).mockResolvedValue({ ...shirt, updated_at: '2026-09-12T13:00:00' });
  const user = await openDetails();
  const oldSrc = screen.getByRole('img').getAttribute('src');
  await user.click(screen.getByRole('button', { name: 'Replace Image' }));
  await user.upload(screen.getByLabelText('New image *'), imageFile());
  submitFileForm('Save Image');
  expect(await screen.findByText('Image replaced.')).toBeInTheDocument();
  expect(screen.getByRole('img').getAttribute('src')).not.toBe(oldSrc);
  expect(clothingItems.replaceImage).toHaveBeenCalledWith(1, expect.any(File));
});

it('requires confirmation before deleting and removes the card after success', async () => {
  vi.mocked(clothingItems.remove).mockResolvedValue(undefined);
  const user = await openDetails();
  await user.click(screen.getByRole('button', { name: 'Delete' }));
  expect(clothingItems.remove).not.toHaveBeenCalled();
  await user.click(screen.getByRole('button', { name: 'Cancel' }));
  expect(clothingItems.remove).not.toHaveBeenCalled();
  await user.click(screen.getByRole('button', { name: 'Delete' }));
  vi.mocked(clothingItems.list).mockResolvedValue([]);
  await user.click(screen.getByRole('button', { name: 'Confirm Delete' }));
  expect(await screen.findByText('Your wardrobe is empty.')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: `View ${shirt.name}` })).not.toBeInTheDocument();
});

it.each(['update', 'replaceImage', 'remove'] as const)('shows %s failure without losing the item', async operation => {
  vi.mocked(clothingItems[operation]).mockRejectedValueOnce(new Error('Operation failed'));
  const user = await openDetails();
  if (operation === 'update') {
    await user.click(screen.getByRole('button', { name: 'Edit' }));
    await user.click(screen.getByRole('button', { name: 'Save Clothing' }));
  } else if (operation === 'replaceImage') {
    await user.click(screen.getByRole('button', { name: 'Replace Image' }));
    await user.upload(screen.getByLabelText('New image *'), imageFile());
    submitFileForm('Save Image');
  } else {
    await user.click(screen.getByRole('button', { name: 'Delete' }));
    await user.click(screen.getByRole('button', { name: 'Confirm Delete' }));
  }
  expect(await screen.findByRole('alert')).toHaveTextContent('Operation failed');
  expect(screen.queryByText('Your wardrobe is empty.')).not.toBeInTheDocument();
});

it('validates nonempty association sets', async () => {
  const user = await openDetails();
  await user.click(screen.getByRole('button', { name: 'Edit' }));
  await user.click(screen.getByLabelText('Spring'));
  await user.click(screen.getByLabelText('Summer'));
  await user.click(screen.getByRole('button', { name: 'Save Clothing' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('at least one season');
  expect(clothingItems.update).not.toHaveBeenCalled();
});

it('prevents repeated submissions while saving', async () => {
  vi.mocked(clothingItems.update).mockReturnValue(new Promise(() => {}));
  const user = await openDetails();
  await user.click(screen.getByRole('button', { name: 'Edit' }));
  await user.click(screen.getByRole('button', { name: 'Save Clothing' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Saving…' })).toBeDisabled());
  expect(screen.getByRole('button', { name: 'Cancel' })).toBeDisabled();
  expect(clothingItems.update).toHaveBeenCalledTimes(1);
});
