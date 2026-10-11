import { beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from '../App';
import { ApiError } from '../api/client';
import { clothingItems } from '../api/clothingItems';
import { profileApi } from '../api/profile';
import { recommendationsApi } from '../api/recommendations';
import { shirt } from '../test/fixtures';
import { dress, recommendationResponse, requestContext, separates } from '../test/recommendations';
import { formalityLabels, occasions, seasons } from '../types/clothing';
import { emptyProfile } from '../types/profile';
import type { RecommendationResponse } from '../types/recommendation';

vi.mock('../api/clothingItems', async importOriginal => ({
  ...await importOriginal<typeof import('../api/clothingItems')>(),
  clothingItems: { list: vi.fn(), get: vi.fn(), create: vi.fn(), update: vi.fn(), replaceImage: vi.fn(), remove: vi.fn() },
}));
vi.mock('../api/profile', () => ({ profileApi: { get: vi.fn(), save: vi.fn() } }));
vi.mock('../api/recommendations', () => ({ recommendationsApi: { generate: vi.fn() } }));

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(clothingItems.list).mockResolvedValue([shirt]);
  vi.mocked(clothingItems.get).mockResolvedValue(shirt);
  vi.mocked(profileApi.get).mockResolvedValue(null);
  vi.mocked(recommendationsApi.generate).mockResolvedValue(recommendationResponse);
});

async function openRecommendations() {
  const user = userEvent.setup();
  render(<App />);
  await screen.findByRole('button', { name: `View ${shirt.name}` });
  await user.click(screen.getByRole('button', { name: 'Recommendations' }));
  return user;
}
function form() { return screen.getByRole('form', { name: 'Recommendation context' }); }
function control(name: string) { return within(form()).getByLabelText(name); }
async function chooseContext(user: ReturnType<typeof userEvent.setup>) {
  await user.selectOptions(control('Occasion'), 'interview');
  await user.selectOptions(control('Season'), 'fall');
  await user.selectOptions(control('Minimum Formality'), '3');
  await user.selectOptions(control('Maximum Formality'), '4');
}
async function generate(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole('button', { name: 'Generate Recommendations' }));
}

it('opens Recommendations with existing enums, formality labels, defaults, and no automatic request', async () => {
  await openRecommendations();
  expect(screen.getByRole('heading', { name: 'Recommendations' })).toHaveFocus();
  expect(screen.getByRole('button', { name: 'Recommendations' })).toHaveAttribute('aria-current', 'page');
  expect(control('Occasion')).toHaveValue('');
  expect(control('Season')).toHaveValue('');
  for (const [name, values] of [['Occasion', occasions], ['Season', seasons]] as const) {
    expect(within(control(name)).getAllByRole('option').map(option => (option as HTMLOptionElement).value)).toEqual(['', ...values]);
  }
  for (const name of ['Minimum Formality', 'Maximum Formality']) {
    expect(within(control(name)).getAllByRole('option').map(option => option.textContent))
      .toEqual(Object.entries(formalityLabels).map(([value, text]) => `${value} - ${text}`));
  }
  expect(control('Minimum Formality')).toHaveValue('1');
  expect(control('Maximum Formality')).toHaveValue('5');
  expect(control('Number of Recommendations')).toHaveValue(3);
  expect(screen.getByText(/Choose your context, then generate/)).toBeInTheDocument();
  expect(recommendationsApi.generate).not.toHaveBeenCalled();
});

it('requires both occasion and season and clears validation after correction', async () => {
  const user = await openRecommendations();
  await generate(user);
  expect(screen.getByRole('alert')).toHaveTextContent('Choose an occasion and a season.');
  await user.selectOptions(control('Occasion'), 'interview');
  await generate(user);
  expect(screen.getByRole('alert')).toBeInTheDocument();
  expect(recommendationsApi.generate).not.toHaveBeenCalled();
  await user.selectOptions(control('Season'), 'fall');
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('rejects minimum formality greater than maximum before requesting', async () => {
  const user = await openRecommendations();
  await chooseContext(user);
  await user.selectOptions(control('Minimum Formality'), '5');
  await generate(user);
  expect(screen.getByRole('alert')).toHaveTextContent('Minimum formality must not exceed maximum formality.');
  expect(recommendationsApi.generate).not.toHaveBeenCalled();
});

it.each(['0', '11', '1.5', ''])('rejects invalid limit %j', async value => {
  const user = await openRecommendations();
  await chooseContext(user);
  fireEvent.change(control('Number of Recommendations'), { target: { value } });
  await generate(user);
  expect(screen.getByRole('alert')).toHaveTextContent('whole number from 1 to 10');
  expect(recommendationsApi.generate).not.toHaveBeenCalled();
});

it('submits numeric context and shows the submitted summary and backend metadata', async () => {
  const user = await openRecommendations();
  await chooseContext(user);
  await generate(user);
  expect(recommendationsApi.generate).toHaveBeenCalledWith(requestContext, expect.any(AbortSignal));
  expect(await screen.findByText('Interview · Fall · Formality 3–4 · Up to 3 outfits')).toBeInTheDocument();
  expect(screen.getByText('Eligible items: 4 · Candidate outfits: 2')).toBeInTheDocument();
  expect(screen.getByText('Saved profile available for color scoring.')).toBeInTheDocument();
});

it('shows loading, disables inputs, and guards duplicate submissions synchronously', async () => {
  let finish!: (response: RecommendationResponse) => void;
  vi.mocked(recommendationsApi.generate).mockReturnValue(new Promise(resolve => { finish = resolve; }));
  const user = await openRecommendations();
  await chooseContext(user);
  fireEvent.submit(form());
  fireEvent.submit(form());
  expect(recommendationsApi.generate).toHaveBeenCalledTimes(1);
  expect(screen.getByRole('button', { name: 'Generating…' })).toBeDisabled();
  expect(control('Occasion')).toBeDisabled();
  expect(screen.getByText('Generating recommendations…')).toHaveAttribute('role', 'status');
  await act(async () => { finish(recommendationResponse); });
  expect(screen.getByRole('button', { name: 'Generate Recommendations' })).toBeEnabled();
});

it('renders separates and dress cards with all returned clothing details and versioned images', async () => {
  const user = await openRecommendations();
  await chooseContext(user); await generate(user);
  for (const [index, outfit] of recommendationResponse.recommendations.entries()) {
    const card = within(screen.getAllByRole('article')[index]);
    expect(card.getByRole('heading', { name: `#${index + 1} · ${outfit.outfit_type === 'dress' ? 'Dress' : 'Separates'}` })).toBeInTheDocument();
    expect(card.getAllByRole('listitem')).toHaveLength(outfit.items.length);
    for (const item of outfit.items) {
      expect(card.getByRole('heading', { name: item.name })).toBeInTheDocument();
      const image = card.getByRole('img', { name: item.name });
      const url = new URL(image.getAttribute('src')!);
      expect(url.pathname).toBe(item.image_url);
      expect(url.searchParams.get('v')).toBe(item.updated_at);
    }
    expect(card.getAllByText('4 - Business formal')).toHaveLength(outfit.items.length);
  }
  const cards = screen.getAllByRole('article');
  for (const detail of ['Top · White', 'Bottom · Navy', 'Footwear · Brown']) expect(within(cards[0]).getByText(detail)).toBeInTheDocument();
  expect(within(cards[1]).getByText('Dress · Orange')).toBeInTheDocument();
  fireEvent.error(within(cards[1]).getByRole('img', { name: 'Orange dress' }));
  expect(within(cards[1]).getByRole('img', { name: 'Orange dress: image unavailable' })).toBeInTheDocument();
});

it('shows backend score components including bonuses, penalties, zero, and total without recomputing', async () => {
  // Deliberately independent totals prove the UI presents authoritative values, not a local sum.
  vi.mocked(recommendationsApi.generate).mockResolvedValue({ ...recommendationResponse, recommendations: [{
    ...dress, score: 9.25, score_breakdown: { ...dress.score_breakdown, total: 8.75 },
  }] });
  const user = await openRecommendations();
  await chooseContext(user); await generate(user);
  const card = screen.getByRole('article');
  expect(within(card).getByText('Score:')).toHaveTextContent('Score: 9.25');
  const breakdown = within(card).getByLabelText('Score breakdown');
  for (const [name, value] of [['Formality fit', '+5.5'], ['Preferred colors', '0'], ['Disliked colors', '-3'], ['Color harmony', '+1'], ['Total', '8.75']]) {
    expect(within(breakdown).getByText(name).nextElementSibling).toHaveTextContent(value);
  }
});

it('keeps API order instead of sorting by score or outfit type', async () => {
  vi.mocked(recommendationsApi.generate).mockResolvedValue({ ...recommendationResponse, recommendations: [dress, separates] });
  const user = await openRecommendations();
  await chooseContext(user); await generate(user);
  expect(screen.getAllByRole('article').map(card => within(card).getByRole('heading', { level: 3 }).textContent))
    .toEqual(['#1 · Dress', '#2 · Separates']);
});

it('treats a missing profile as informational and still shows recommendations', async () => {
  vi.mocked(recommendationsApi.generate).mockResolvedValue({ ...recommendationResponse, profile_applied: false });
  const user = await openRecommendations();
  await chooseContext(user); await generate(user);
  expect(screen.getByText('No saved color preferences were applied.')).toBeInTheDocument();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  expect(screen.getAllByRole('article')).toHaveLength(2);
});

it('shows a helpful empty state without changing filters or retrying automatically', async () => {
  vi.mocked(recommendationsApi.generate).mockResolvedValue({ recommendations: [], eligible_item_count: 1, candidate_count: 0, profile_applied: false });
  const user = await openRecommendations();
  await chooseContext(user); await generate(user);
  expect(screen.getByText('No complete outfit matches the selected occasion, season, and formality.')).toBeInTheDocument();
  expect(screen.getByText('Eligible items: 1 · Candidate outfits: 0')).toBeInTheDocument();
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  expect(control('Occasion')).toHaveValue('interview');
  expect(control('Season')).toHaveValue('fall');
  expect(recommendationsApi.generate).toHaveBeenCalledTimes(1);
});

it.each([
  new ApiError('limit: Input should be less than or equal to 10', 422),
  new Error('Cannot reach the wardrobe API. Check that the backend is running and try again.'),
])('shows API errors and permits retry with the same input: %s', async error => {
  vi.mocked(recommendationsApi.generate).mockRejectedValueOnce(error);
  const user = await openRecommendations();
  await chooseContext(user); await generate(user);
  expect(screen.getByRole('alert')).toHaveTextContent(error.message);
  expect(screen.queryByText(/No complete outfit matches/)).not.toBeInTheDocument();
  expect(control('Occasion')).toHaveValue('interview');
  await generate(user);
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  expect(screen.getAllByRole('article')).toHaveLength(2);
});

it('requests fresh results for identical input and clears previous results after context changes', async () => {
  const user = await openRecommendations();
  await chooseContext(user); await generate(user);
  vi.mocked(recommendationsApi.generate).mockResolvedValue({ ...recommendationResponse, recommendations: [dress] });
  await generate(user);
  expect(recommendationsApi.generate).toHaveBeenCalledTimes(2);
  expect(screen.getAllByRole('article')).toHaveLength(1);
  await user.selectOptions(control('Season'), 'winter');
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  expect(screen.queryByText('Request summary')).not.toBeInTheDocument();
  await generate(user);
  expect(recommendationsApi.generate).toHaveBeenLastCalledWith({ ...requestContext, season: 'winter' }, expect.any(AbortSignal));
  expect(screen.getByText(/Interview · Winter · Formality 3–4/)).toBeInTheDocument();
});

it('aborts in-flight requests on navigation and ignores late responses', async () => {
  let finish!: (response: RecommendationResponse) => void;
  vi.mocked(recommendationsApi.generate).mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
  const user = await openRecommendations();
  await chooseContext(user); await generate(user);
  const signal = vi.mocked(recommendationsApi.generate).mock.calls[0][1]!;
  await user.click(screen.getByRole('button', { name: 'My Wardrobe' }));
  expect(signal.aborted).toBe(true);
  await user.click(screen.getByRole('button', { name: 'Recommendations' }));
  await act(async () => { finish(recommendationResponse); });
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  expect(control('Occasion')).toHaveValue('');
  await chooseContext(user); await generate(user);
  expect(screen.getAllByRole('article')).toHaveLength(2);
});

it('preserves wardrobe filter drafts, applied search/sort, and details across section switches', async () => {
  const user = await openRecommendations();
  await user.click(screen.getByRole('button', { name: 'My Wardrobe' }));
  await user.type(screen.getByLabelText('Search wardrobe'), 'Oxford');
  await user.selectOptions(screen.getByLabelText('Sort by'), 'name');
  await user.click(screen.getByRole('button', { name: 'Apply' }));
  await screen.findByRole('button', { name: `View ${shirt.name}` });
  await user.selectOptions(screen.getByLabelText('Color'), 'navy');
  await user.click(screen.getByRole('button', { name: 'Recommendations' }));
  await chooseContext(user); await generate(user);
  await user.click(screen.getByRole('button', { name: 'My Wardrobe' }));
  expect(screen.getByLabelText('Search wardrobe')).toHaveValue('Oxford');
  expect(screen.getByLabelText('Sort by')).toHaveValue('name');
  expect(screen.getByLabelText('Color')).toHaveValue('navy');
  expect(clothingItems.list).toHaveBeenCalledTimes(2);
  await user.click(screen.getByRole('button', { name: `View ${shirt.name}` }));
  await screen.findByRole('heading', { name: shirt.name });
  await user.click(screen.getByRole('button', { name: 'Recommendations' }));
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'My Wardrobe' }));
  expect(screen.getByRole('heading', { name: shirt.name })).toBeInTheDocument();
  expect(clothingItems.update).not.toHaveBeenCalled();
  expect(clothingItems.remove).not.toHaveBeenCalled();
});

it('can save Preferences, return to a fresh Recommendations view, and reload the saved profile', async () => {
  const saved = { ...emptyProfile(), hair_color: 'brown', created_at: 'now', updated_at: 'now' };
  vi.mocked(profileApi.save).mockResolvedValue(saved);
  const user = await openRecommendations();
  await chooseContext(user); await generate(user);
  await user.click(screen.getByRole('button', { name: 'Preferences' }));
  await screen.findByRole('button', { name: 'Save Preferences' });
  await user.type(screen.getByLabelText('Hair Color'), 'brown');
  await user.click(screen.getByRole('button', { name: 'Save Preferences' }));
  await screen.findByText('Preferences saved.');
  await user.click(screen.getByRole('button', { name: 'Recommendations' }));
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  await chooseContext(user); await generate(user);
  expect(recommendationsApi.generate).toHaveBeenCalledTimes(2);
  vi.mocked(profileApi.get).mockResolvedValue(saved);
  await user.click(screen.getByRole('button', { name: 'Preferences' }));
  expect(await screen.findByDisplayValue('brown')).toBeInTheDocument();
});
