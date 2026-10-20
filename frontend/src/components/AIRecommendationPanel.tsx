import { useEffect, useRef, useState } from 'react';
import { ApiError, errorMessage } from '../api/client';
import { aiRecommendationsApi } from '../api/aiRecommendations';
import { label, seasons } from '../types/clothing';
import type { AIRecommendationResponse } from '../types/aiRecommendation';
import { RecommendationResults } from './RecommendationResults';

const unavailable = 'AI interpretation is currently unavailable. You can still choose the criteria manually below.';

export function AIRecommendationPanel() {
  const [result, setResult] = useState<AIRecommendationResponse | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const activeRequest = useRef<AbortController | null>(null);

  useEffect(() => () => {
    activeRequest.current?.abort();
    activeRequest.current = null;
  }, []);

  async function generate(event: React.SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (activeRequest.current) return;
    setError(''); setResult(null);
    const form = new FormData(event.currentTarget);
    const prompt = String(form.get('prompt') || '').trim();
    const season = seasons.find(value => value === form.get('season'));
    const limit = Number(form.get('limit'));
    if (!prompt || prompt.length > 1000) {
      setError('Describe what you are dressing for using 1–1000 characters.');
      return;
    }
    if (!season) {
      setError('Choose a season for your AI request.');
      return;
    }
    if (!Number.isInteger(limit) || limit < 1 || limit > 10) {
      setError('Number of recommendations must be a whole number from 1 to 10.');
      return;
    }
    const controller = new AbortController();
    activeRequest.current = controller;
    setBusy(true);
    try {
      const response = await aiRecommendationsApi.generate({ prompt, season, limit }, controller.signal);
      if (!controller.signal.aborted) setResult(response);
    } catch (error) {
      if (!controller.signal.aborted) {
        setError(error instanceof ApiError && error.status === 422 ? errorMessage(error) : unavailable);
      }
    } finally {
      if (!controller.signal.aborted) {
        activeRequest.current = null;
        setBusy(false);
      }
    }
  }

  return <section aria-label="Describe with AI" className="ai-recommendations">
    <h2>Describe with AI</h2>
    <p>AI interprets the occasion and formality, then explains the results. The rule-based engine alone selects, scores, and ranks your wardrobe outfits.</p>
    <form className="filter-panel" aria-label="AI recommendation context" aria-busy={busy} noValidate
      onSubmit={generate} onChange={() => { setError(''); setResult(null); }}>
      <fieldset disabled={busy}>
        <label>Describe what you're dressing for
          <textarea name="prompt" rows={3} maxLength={1000} required aria-describedby="ai-request-help"
            placeholder="I have a software engineering interview. I want to look professional, but not too formal." />
        </label>
        <p id="ai-request-help"><small>Your description is sent to OpenAI to interpret your request. To explain recommendations, selected clothing names, categories, colors, and formality, request context, scores, and relevant saved color preferences are also sent. Clothing images and your full wardrobe are not sent. Avoid sensitive information in descriptions or clothing names.</small></p>
        <div className="filter-grid">
          <label>Season<select name="season" defaultValue="" required>
            <option value="">Choose season</option>
            {seasons.map(value => <option key={value} value={value}>{label(value)}</option>)}
          </select></label>
          <label>Number of Recommendations<input name="limit" type="number" min={1} max={10} step={1} defaultValue={3} required /></label>
        </div>
        <small>Select the season yourself; no weather or location is detected.</small>
        <div className="actions"><button type="submit" disabled={busy}>{busy ? 'Interpreting…' : 'Interpret & Recommend'}</button></div>
      </fieldset>
    </form>
    {error && <p role="alert" className="error">{error}</p>}
    {busy && <p role="status">Interpreting your request and preparing outfit recommendations…</p>}
    {result && <>
      <div className="panel ai-interpretation">
        <h3>AI interpretation</h3>
        <dl>
          <div><dt>Occasion</dt><dd>{label(result.interpretation.occasion)}</dd></div>
          <div><dt>Formality</dt><dd>{result.interpretation.formality_min}–{result.interpretation.formality_max}</dd></div>
          <div><dt>Season</dt><dd>{label(result.context.season)}</dd></div>
          <div><dt>Interpretation</dt><dd>{result.interpretation.summary}</dd></div>
        </dl>
        <p><small>The outfits and scores below come from the deterministic wardrobe engine, not OpenAI.</small></p>
      </div>
      {result.explanation_status === 'unavailable' && result.result.recommendations.length > 0 &&
        <p role="status">AI explanations are temporarily unavailable. Your outfit recommendations are still available below.</p>}
      <RecommendationResults context={result.context} response={result.result}
        explanations={result.explanation_status === 'available' ? result.explanations : undefined} />
    </>}
  </section>;
}
