import { beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from '../App';
import { ApiError } from '../api/client';
import { aiRecommendationsApi } from '../api/aiRecommendations';
import { clothingItems } from '../api/clothingItems';
import { profileApi } from '../api/profile';
import { recommendationsApi } from '../api/recommendations';
import { shirt } from '../test/fixtures';
import { recommendationResponse, requestContext } from '../test/recommendations';
import type { AIRecommendationResponse } from '../types/aiRecommendation';

vi.mock('../api/clothingItems', async importOriginal => ({
  ...await importOriginal<typeof import('../api/clothingItems')>(),
  clothingItems: { list: vi.fn(), get: vi.fn(), create: vi.fn(), update: vi.fn(), replaceImage: vi.fn(), remove: vi.fn() },
}));
vi.mock('../api/profile', () => ({ profileApi: { get: vi.fn(), save: vi.fn() } }));
vi.mock('../api/recommendations', () => ({ recommendationsApi: { generate: vi.fn() } }));
vi.mock('../api/aiRecommendations', () => ({ aiRecommendationsApi: { generate: vi.fn() } }));

const response: AIRecommendationResponse = {
  interpretation: { occasion: 'interview', formality_min: 3, formality_max: 4, summary: 'Professional interview clothing without being overdressed.' },
  context: requestContext, result: recommendationResponse,
};
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(clothingItems.list).mockResolvedValue([shirt]);
  vi.mocked(profileApi.get).mockResolvedValue(null);
  vi.mocked(recommendationsApi.generate).mockResolvedValue(recommendationResponse);
  vi.mocked(aiRecommendationsApi.generate).mockResolvedValue(response);
});
async function open() {
  const user = userEvent.setup();
  render(<App />);
  await screen.findByRole('button', { name: `View ${shirt.name}` });
  await user.click(screen.getByRole('button', { name: 'Recommendations' }));
  return user;
}
const aiRegion = () => screen.getByRole('region', { name: 'Describe with AI' });
const aiForm = () => screen.getByRole('form', { name: 'AI recommendation context' });
const manual = () => within(screen.getByRole('region', { name: 'Manual recommendations' }));
const control = (label: string) => within(aiForm()).getByLabelText(label);
const promptInput = () => control("Describe what you're dressing for");
async function fill(user: ReturnType<typeof userEvent.setup>) {
  await user.type(promptInput(), '  Interview please  ');
  await user.selectOptions(control('Season'), 'fall');
}
async function submit(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole('button', { name: 'Interpret & Recommend' }));
}

it('renders independent AI and manual sections, privacy notice, and defaults', async () => {
  await open();
  expect(screen.getByRole('heading', { name: 'Describe with AI' })).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'Choose criteria manually' })).toBeInTheDocument();
  expect(promptInput()).toHaveAttribute('maxlength', '1000');
  expect(control('Season')).toHaveValue('');
  expect(control('Number of Recommendations')).toHaveValue(3);
  expect(screen.getByText(/no weather or location is detected/)).toBeInTheDocument();
  expect(screen.getByText(/Stored wardrobe images, items, and profile data are not sent/)).toBeInTheDocument();
  expect(aiRecommendationsApi.generate).not.toHaveBeenCalled();
});

it.each(['', '   ', 'x'.repeat(1001)])('rejects blank or oversized prompt (length %s)', async prompt => {
  const user = await open();
  fireEvent.change(promptInput(), { target: { value: prompt } });
  await submit(user);
  expect(within(aiRegion()).getByRole('alert')).toHaveTextContent('1–1000 characters');
  expect(aiRecommendationsApi.generate).not.toHaveBeenCalled();
});

it('requires an explicitly selected season', async () => {
  const user = await open();
  await user.type(promptInput(), 'Interview please');
  await submit(user);
  expect(within(aiRegion()).getByRole('alert')).toHaveTextContent('Choose a season');
  expect(aiRecommendationsApi.generate).not.toHaveBeenCalled();
});

it.each(['0', '11', '1.5', ''])('rejects invalid AI count %j', async value => {
  const user = await open();
  await fill(user);
  fireEvent.change(control('Number of Recommendations'), { target: { value } });
  await submit(user);
  expect(within(aiRegion()).getByRole('alert')).toHaveTextContent('whole number from 1 to 10');
  expect(aiRecommendationsApi.generate).not.toHaveBeenCalled();
});

it('sends trimmed text, selected season, numeric limit, and a cancellation signal', async () => {
  const user = await open();
  await fill(user);
  await user.clear(control('Number of Recommendations'));
  await user.type(control('Number of Recommendations'), '2');
  await submit(user);
  expect(aiRecommendationsApi.generate).toHaveBeenCalledWith({ prompt: 'Interview please', season: 'fall', limit: 2 }, expect.any(AbortSignal));
});

it('shows interpretation above shared ranked cards with unchanged score breakdowns', async () => {
  const user = await open();
  await fill(user); await submit(user);
  const region = within(aiRegion());
  const interpretation = region.getByRole('heading', { name: 'AI interpretation' }).parentElement!;
  expect(within(interpretation).getByText('Interview')).toBeInTheDocument();
  expect(within(interpretation).getByText('3–4')).toBeInTheDocument();
  expect(within(interpretation).getByText('Fall')).toBeInTheDocument();
  expect(within(interpretation).getByText(response.interpretation.summary)).toBeInTheDocument();
  const cards = region.getAllByRole('article');
  expect(cards).toHaveLength(2);
  expect(interpretation.compareDocumentPosition(cards[0]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(within(cards[0]).getByRole('heading', { name: '#1 · Separates' })).toBeInTheDocument();
  expect(within(cards[1]).getByRole('heading', { name: '#2 · Dress' })).toBeInTheDocument();
  expect(within(cards[0]).getByRole('img', { name: shirt.name })).toHaveAttribute('src', expect.stringContaining('/1/image?v='));
  expect(within(cards[0]).getByText('Score:')).toHaveTextContent('11.5');
  expect(within(cards[0]).getByLabelText('Score breakdown')).toHaveTextContent('Formality fit+5.5Preferred colors+4Disliked colors0Color harmony+2Total11.5');
});

it('uses human-readable enum labels for formal events', async () => {
  vi.mocked(aiRecommendationsApi.generate).mockResolvedValue({
    ...response, interpretation: { ...response.interpretation, occasion: 'formal_event' },
    context: { ...response.context, occasion: 'formal_event' },
  });
  const user = await open();
  await fill(user); await submit(user);
  expect(within(aiRegion()).getByText('Formal event')).toBeInTheDocument();
});

it('shows loading and blocks duplicate submission while manual remains available', async () => {
  let finish!: (value: AIRecommendationResponse) => void;
  vi.mocked(aiRecommendationsApi.generate).mockReturnValue(new Promise(resolve => { finish = resolve; }));
  const user = await open();
  await fill(user);
  fireEvent.submit(aiForm()); fireEvent.submit(aiForm());
  expect(aiRecommendationsApi.generate).toHaveBeenCalledTimes(1);
  expect(screen.getByRole('button', { name: 'Interpreting…' })).toBeDisabled();
  expect(promptInput()).toBeDisabled();
  expect(within(aiRegion()).getByRole('status')).toHaveTextContent('Interpreting your request');
  expect(manual().getByRole('button', { name: 'Generate Recommendations' })).toBeEnabled();
  await act(async () => { finish(response); });
  expect(screen.getByRole('button', { name: 'Interpret & Recommend' })).toBeEnabled();
});

it('keeps the AI interpretation when there are no complete outfits', async () => {
  vi.mocked(aiRecommendationsApi.generate).mockResolvedValue({ ...response, result: {
    recommendations: [], eligible_item_count: 1, candidate_count: 0, profile_applied: false,
  } });
  const user = await open();
  await fill(user); await submit(user);
  const region = within(aiRegion());
  expect(region.getByText(response.interpretation.summary)).toBeInTheDocument();
  expect(region.getByText(/No complete outfit matches/)).toBeInTheDocument();
  expect(region.queryByRole('article')).not.toBeInTheDocument();
  expect(aiRecommendationsApi.generate).toHaveBeenCalledTimes(1);
});

it.each([new ApiError('PRIVATE_PROVIDER_DETAILS', 503), new Error('PRIVATE_NETWORK_DETAILS')])('sanitizes failures and leaves manual recommendations usable: %s', async error => {
  vi.mocked(aiRecommendationsApi.generate).mockRejectedValue(error);
  const user = await open();
  await fill(user); await submit(user);
  expect(within(aiRegion()).getByRole('alert')).toHaveTextContent('choose the criteria manually below');
  expect(screen.queryByText(/PRIVATE_/)).not.toBeInTheDocument();
  expect(promptInput()).toHaveValue('  Interview please  ');
  await user.selectOptions(manual().getByLabelText('Occasion'), 'interview');
  await user.selectOptions(manual().getByLabelText('Season'), 'fall');
  await user.click(manual().getByRole('button', { name: 'Generate Recommendations' }));
  expect(await manual().findAllByRole('article')).toHaveLength(2);
});

it('displays backend validation errors and supports correction and retry', async () => {
  vi.mocked(aiRecommendationsApi.generate).mockRejectedValueOnce(new ApiError('prompt: Invalid input', 422));
  const user = await open();
  await fill(user); await submit(user);
  expect(within(aiRegion()).getByRole('alert')).toHaveTextContent('prompt: Invalid input');
  await user.type(promptInput(), ' today');
  expect(within(aiRegion()).queryByRole('alert')).not.toBeInTheDocument();
  await submit(user);
  expect(within(aiRegion()).getAllByRole('article')).toHaveLength(2);
});

it.each(['prompt', 'season', 'limit'])('clears stale AI output when %s changes', async field => {
  const user = await open();
  await fill(user); await submit(user);
  if (field === 'prompt') await user.type(promptInput(), ' today');
  if (field === 'season') await user.selectOptions(control('Season'), 'winter');
  if (field === 'limit') fireEvent.change(control('Number of Recommendations'), { target: { value: '1' } });
  expect(within(aiRegion()).queryByRole('heading', { name: 'AI interpretation' })).not.toBeInTheDocument();
  expect(within(aiRegion()).queryByRole('article')).not.toBeInTheDocument();
});

it('regenerates identical input and keeps manual inputs and results separate', async () => {
  const user = await open();
  await user.selectOptions(manual().getByLabelText('Occasion'), 'dinner');
  await user.selectOptions(manual().getByLabelText('Season'), 'summer');
  await user.click(manual().getByRole('button', { name: 'Generate Recommendations' }));
  await fill(user); await submit(user); await submit(user);
  expect(aiRecommendationsApi.generate).toHaveBeenCalledTimes(2);
  expect(manual().getByLabelText('Occasion')).toHaveValue('dinner');
  expect(manual().getByLabelText('Season')).toHaveValue('summer');
  expect(manual().getAllByRole('article')).toHaveLength(2);
  await user.type(promptInput(), ' now');
  expect(manual().getAllByRole('article')).toHaveLength(2);
});

it('aborts on leaving, ignores late responses, and preserves Wardrobe/Preferences navigation', async () => {
  let finish!: (value: AIRecommendationResponse) => void;
  vi.mocked(aiRecommendationsApi.generate).mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
  const user = await open();
  await fill(user); await submit(user);
  const signal = vi.mocked(aiRecommendationsApi.generate).mock.calls[0][1]!;
  await user.click(screen.getByRole('button', { name: 'Preferences' }));
  expect(signal.aborted).toBe(true);
  expect(await screen.findByRole('button', { name: 'Save Preferences' })).toBeEnabled();
  await user.click(screen.getByRole('button', { name: 'Recommendations' }));
  await act(async () => { finish(response); });
  expect(within(aiRegion()).queryByRole('article')).not.toBeInTheDocument();
  expect(promptInput()).toHaveValue('');
  await fill(user); await submit(user);
  expect(within(aiRegion()).getAllByRole('article')).toHaveLength(2);
  await user.click(screen.getByRole('button', { name: 'My Wardrobe' }));
  expect(screen.getByRole('button', { name: `View ${shirt.name}` })).toBeInTheDocument();
  expect(clothingItems.list).toHaveBeenCalledTimes(1);
});
