import { beforeEach, expect, it, vi } from 'vitest';
import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from '../App';
import { clothingItems } from '../api/clothingItems';
import { profileApi } from '../api/profile';
import { shirt } from '../test/fixtures';
import { emptyProfile, type UserProfileRead } from '../types/profile';

vi.mock('../api/clothingItems', async importOriginal => ({
  ...await importOriginal<typeof import('../api/clothingItems')>(),
  clothingItems: { list: vi.fn(), get: vi.fn(), create: vi.fn(), update: vi.fn(), replaceImage: vi.fn(), remove: vi.fn() },
}));
vi.mock('../api/profile', () => ({ profileApi: { get: vi.fn(), save: vi.fn() } }));

const existing: UserProfileRead = {
  preferred_colors: ['navy', 'white', 'gray'], disliked_colors: ['orange'],
  common_occasions: ['casual', 'work', 'interview'], hair_color: 'blonde',
  eye_color: 'hazel', style_preferences: 'Minimal outfits', design_preferences: 'No large logos',
  created_at: '2026-10-08T10:00:00Z', updated_at: '2026-10-08T10:00:00Z',
};

beforeEach(() => {
  vi.mocked(clothingItems.list).mockResolvedValue([shirt]);
  vi.mocked(clothingItems.get).mockResolvedValue(shirt);
  vi.mocked(profileApi.get).mockResolvedValue(null);
  vi.mocked(profileApi.save).mockImplementation(async values => ({ ...existing, ...values }));
});

async function openPreferences() {
  const user = userEvent.setup();
  render(<App />);
  await screen.findByRole('button', { name: `View ${shirt.name}` });
  await user.click(screen.getByRole('button', { name: 'Preferences' }));
  return user;
}

function checkbox(group: string, name: string) {
  return within(screen.getByRole('group', { name: group })).getByRole('checkbox', { name });
}

it('navigates to an empty editable form for a missing profile', async () => {
  await openPreferences();
  expect(await screen.findByText(/No profile has been created yet/)).toBeInTheDocument();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  expect(screen.getByLabelText('Hair Color')).toHaveValue('');
  expect(screen.getByLabelText('Eye Color')).toHaveValue('');
  expect(screen.getAllByRole('checkbox').every(input => !(input as HTMLInputElement).checked)).toBe(true);
  expect(screen.getByRole('button', { name: 'Save Preferences' })).toBeEnabled();
});

it('loads every existing profile field', async () => {
  vi.mocked(profileApi.get).mockResolvedValue(existing);
  await openPreferences();
  expect(await screen.findByDisplayValue('blonde')).toBeInTheDocument();
  expect(screen.getByLabelText('Eye Color')).toHaveValue('hazel');
  expect(screen.getByLabelText('Style Preferences')).toHaveValue('Minimal outfits');
  expect(screen.getByLabelText('Design Preferences')).toHaveValue('No large logos');
  for (const color of ['Navy', 'White', 'Gray']) expect(checkbox('Preferred Colors', color)).toBeChecked();
  expect(checkbox('Disliked Colors', 'Orange')).toBeChecked();
  for (const occasion of ['Casual', 'Work', 'Interview']) expect(checkbox('Common Occasions', occasion)).toBeChecked();
});

it('selects all groups, edits text, sends complete normalized payload, and shows saved values', async () => {
  const user = await openPreferences();
  await screen.findByRole('button', { name: 'Save Preferences' });
  await user.click(checkbox('Preferred Colors', 'Navy'));
  await user.click(checkbox('Disliked Colors', 'Orange'));
  await user.click(checkbox('Common Occasions', 'Work'));
  await user.type(screen.getByLabelText('Hair Color'), '  blonde  ');
  await user.type(screen.getByLabelText('Eye Color'), ' hazel ');
  await user.type(screen.getByLabelText('Style Preferences'), ' Minimal outfits ');
  await user.type(screen.getByLabelText('Design Preferences'), ' No large logos ');
  await user.click(screen.getByRole('button', { name: 'Save Preferences' }));
  await screen.findByText('Preferences saved.');
  expect(profileApi.save).toHaveBeenCalledWith({
    preferred_colors: ['navy'], disliked_colors: ['orange'], common_occasions: ['work'],
    hair_color: 'blonde', eye_color: 'hazel', style_preferences: 'Minimal outfits',
    design_preferences: 'No large logos',
  });
  expect(screen.getByLabelText('Hair Color')).toHaveValue('blonde');
  expect(screen.queryByText(/No profile has been created yet/)).not.toBeInTheDocument();
});

it('reloads saved preferences after leaving, replaces selections, and preserves wardrobe state', async () => {
  let stored: UserProfileRead | null = null;
  vi.mocked(profileApi.get).mockImplementation(async () => stored);
  vi.mocked(profileApi.save).mockImplementation(async values => {
    stored = { ...existing, ...values };
    return stored;
  });
  const user = await openPreferences();
  await screen.findByRole('button', { name: 'Save Preferences' });
  await user.click(checkbox('Preferred Colors', 'Navy'));
  await user.click(checkbox('Preferred Colors', 'White'));
  await user.click(checkbox('Disliked Colors', 'Orange'));
  await user.click(checkbox('Common Occasions', 'Work'));
  await user.click(screen.getByRole('button', { name: 'Save Preferences' }));
  await screen.findByText('Preferences saved.');
  await user.click(screen.getByRole('button', { name: 'My Wardrobe' }));
  await user.click(screen.getByRole('button', { name: `View ${shirt.name}` }));
  await screen.findByRole('heading', { name: shirt.name });
  await user.click(screen.getByRole('button', { name: 'Preferences' }));
  await screen.findByRole('button', { name: 'Save Preferences' });
  expect(checkbox('Preferred Colors', 'Navy')).toBeChecked();
  await user.click(checkbox('Preferred Colors', 'Navy'));
  await user.click(checkbox('Preferred Colors', 'Blue'));
  await user.click(checkbox('Disliked Colors', 'Orange'));
  await user.click(checkbox('Common Occasions', 'Work'));
  await user.click(checkbox('Common Occasions', 'Dinner'));
  await user.click(screen.getByRole('button', { name: 'Save Preferences' }));
  await screen.findByText('Preferences saved.');
  expect(profileApi.save).toHaveBeenLastCalledWith({
    ...emptyProfile(), preferred_colors: ['white', 'blue'], common_occasions: ['dinner'],
  });
  await user.click(screen.getByRole('button', { name: 'My Wardrobe' }));
  expect(screen.getByRole('heading', { name: shirt.name })).toBeInTheDocument();
  expect(clothingItems.update).not.toHaveBeenCalled();
  expect(clothingItems.remove).not.toHaveBeenCalled();
  expect(clothingItems.list).toHaveBeenCalledTimes(1);
});

it('clears every field and sends null text and empty lists without timestamps', async () => {
  vi.mocked(profileApi.get).mockResolvedValue(existing);
  const user = await openPreferences();
  await screen.findByDisplayValue('blonde');
  for (const input of screen.getAllByRole('checkbox')) {
    if ((input as HTMLInputElement).checked) await user.click(input);
  }
  for (const label of ['Hair Color', 'Eye Color', 'Style Preferences', 'Design Preferences']) {
    await user.clear(screen.getByLabelText(label));
  }
  await user.click(screen.getByRole('button', { name: 'Save Preferences' }));
  await screen.findByText('Preferences saved.');
  expect(profileApi.save).toHaveBeenCalledWith(emptyProfile());
  await user.click(screen.getByRole('button', { name: 'Save Preferences' }));
  expect(profileApi.save).toHaveBeenLastCalledWith(emptyProfile());
});

it('clearly rejects conflicting colors and allows correction', async () => {
  const user = await openPreferences();
  await screen.findByRole('button', { name: 'Save Preferences' });
  await user.click(checkbox('Preferred Colors', 'Blue'));
  await user.click(checkbox('Disliked Colors', 'Blue'));
  expect(screen.getByRole('alert')).toHaveTextContent('both preferred and disliked: Blue');
  expect(screen.getByRole('button', { name: 'Save Preferences' })).toBeDisabled();
  expect(profileApi.save).not.toHaveBeenCalled();
  await user.click(checkbox('Disliked Colors', 'Blue'));
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Save Preferences' })).toBeEnabled();
});

it('retains input and shows save failure, then supports retry', async () => {
  vi.mocked(profileApi.save).mockRejectedValueOnce(new Error('Unable to save preferences.'));
  const user = await openPreferences();
  await screen.findByRole('button', { name: 'Save Preferences' });
  await user.type(screen.getByLabelText('Eye Color'), 'hazel');
  await user.click(screen.getByRole('button', { name: 'Save Preferences' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Unable to save preferences.');
  expect(screen.getByLabelText('Eye Color')).toHaveValue('hazel');
  expect(screen.queryByText('Preferences saved.')).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Save Preferences' }));
  await screen.findByText('Preferences saved.');
});

it('shows saving state and disables edits/navigation until save completes', async () => {
  let finish!: (profile: UserProfileRead) => void;
  vi.mocked(profileApi.save).mockReturnValue(new Promise(resolve => { finish = resolve; }));
  const user = await openPreferences();
  await screen.findByRole('button', { name: 'Save Preferences' });
  await user.click(screen.getByRole('button', { name: 'Save Preferences' }));
  expect(screen.getByRole('button', { name: 'Saving…' })).toBeDisabled();
  expect(screen.getByLabelText('Hair Color')).toBeDisabled();
  expect(screen.getByRole('button', { name: 'My Wardrobe' })).toBeDisabled();
  await act(async () => { finish(existing); });
  await screen.findByText('Preferences saved.');
  expect(screen.getByRole('button', { name: 'My Wardrobe' })).toBeEnabled();
});

it('shows load failures without an editable blank form and retries', async () => {
  vi.mocked(profileApi.get).mockRejectedValueOnce(new Error('Backend unavailable'));
  const user = await openPreferences();
  expect(await screen.findByRole('alert')).toHaveTextContent('Backend unavailable');
  expect(screen.queryByRole('button', { name: 'Save Preferences' })).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('button', { name: 'Save Preferences' })).toBeEnabled();
});

it('shows loading and ignores an old response after leaving preferences', async () => {
  let finish!: (profile: UserProfileRead) => void;
  vi.mocked(profileApi.get).mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
  const user = await openPreferences();
  expect(screen.getByText('Loading preferences…')).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'My Wardrobe' }));
  await act(async () => { finish(existing); });
  expect(screen.getByRole('heading', { name: 'My Wardrobe' })).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Preferences' }));
  await waitFor(() => expect(screen.getByLabelText('Hair Color')).toHaveValue(''));
});
