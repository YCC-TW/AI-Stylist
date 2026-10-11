import { useEffect, useRef, useState } from 'react';
import { errorMessage } from '../api/client';
import { recommendationsApi } from '../api/recommendations';
import { RecommendationCard } from '../components/RecommendationCard';
import { formalityLabels, label, occasions, seasons, type FormalityLevel } from '../types/clothing';
import type { RecommendationRequest, RecommendationResponse } from '../types/recommendation';

interface Result {
  context: RecommendationRequest;
  response: RecommendationResponse;
}

export function RecommendationsPage() {
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const activeRequest = useRef<AbortController | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    heading.current?.focus();
    return () => {
      activeRequest.current?.abort();
      activeRequest.current = null;
    };
  }, []);

  async function generate(event: React.SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    // A synchronous guard also blocks repeated submit events before React renders.
    if (activeRequest.current) return;
    setError(''); setResult(null);
    const form = new FormData(event.currentTarget);
    const occasion = occasions.find(value => value === form.get('occasion'));
    const season = seasons.find(value => value === form.get('season'));
    const minimum = Number(form.get('formality_min'));
    const maximum = Number(form.get('formality_max'));
    const limit = Number(form.get('limit'));
    if (!occasion || !season) {
      setError('Choose an occasion and a season.');
      return;
    }
    if (![minimum, maximum].every(value => Number.isInteger(value) && value >= 1 && value <= 5)) {
      setError('Choose minimum and maximum formality from 1 to 5.');
      return;
    }
    if (minimum > maximum) {
      setError('Minimum formality must not exceed maximum formality.');
      return;
    }
    if (!Number.isInteger(limit) || limit < 1 || limit > 10) {
      setError('Number of recommendations must be a whole number from 1 to 10.');
      return;
    }
    const context: RecommendationRequest = {
      occasion, season, formality_min: minimum as FormalityLevel,
      formality_max: maximum as FormalityLevel, limit,
    };
    const controller = new AbortController();
    activeRequest.current = controller;
    setBusy(true);
    try {
      const response = await recommendationsApi.generate(context, controller.signal);
      if (!controller.signal.aborted) setResult({ context, response });
    } catch (error) {
      if (!controller.signal.aborted) setError(errorMessage(error));
    } finally {
      if (!controller.signal.aborted) {
        activeRequest.current = null;
        setBusy(false);
      }
    }
  }

  return <main>
    <h1 tabIndex={-1} ref={heading}>Recommendations</h1>
    <p>Find complete outfits using only clothes in your wardrobe. Choose a context to get started.</p>
    <form className="filter-panel" aria-label="Recommendation context" aria-busy={busy}
      noValidate onSubmit={generate} onChange={() => { setError(''); setResult(null); }}>
      <fieldset disabled={busy}>
        <div className="filter-grid">
          <label>Occasion<select name="occasion" defaultValue="" required>
            <option value="">Choose occasion</option>
            {occasions.map(value => <option key={value} value={value}>{label(value)}</option>)}
          </select></label>
          <label>Season<select name="season" defaultValue="" required>
            <option value="">Choose season</option>
            {seasons.map(value => <option key={value} value={value}>{label(value)}</option>)}
          </select></label>
          {(['formality_min', 'formality_max'] as const).map(field => <label key={field}>
            {field === 'formality_min' ? 'Minimum Formality' : 'Maximum Formality'}
            <select name={field} defaultValue={field === 'formality_min' ? '1' : '5'} required>
              {Object.entries(formalityLabels).map(([value, text]) => <option key={value} value={value}>{value} - {text}</option>)}
            </select>
          </label>)}
          <label>Number of Recommendations<input name="limit" type="number" min={1} max={10} step={1} defaultValue={3} required /></label>
        </div>
        <div className="actions"><button type="submit" disabled={busy}>{busy ? 'Generating…' : 'Generate Recommendations'}</button></div>
      </fieldset>
    </form>
    {error && <p role="alert" className="error">{error}</p>}
    {busy && <p role="status">Generating recommendations…</p>}
    {!result && !busy && !error && <p>Choose your context, then generate recommendations. Each request uses the current wardrobe and saved preferences.</p>}
    {result && <section aria-labelledby="recommendation-results-heading">
      <h2 id="recommendation-results-heading">Ranked outfits</h2>
      <p role="status">{result.response.recommendations.length} recommendation{result.response.recommendations.length === 1 ? '' : 's'} returned.</p>
      <div className="recommendation-summary">
        <h3>Request summary</h3>
        <p>{label(result.context.occasion)} · {label(result.context.season)} · Formality {result.context.formality_min}–{result.context.formality_max} · Up to {result.context.limit} outfits</p>
        <p>Eligible items: {result.response.eligible_item_count} · Candidate outfits: {result.response.candidate_count}</p>
        <p>{result.response.profile_applied ? 'Saved profile available for color scoring.' : 'No saved color preferences were applied.'}</p>
      </div>
      {result.response.recommendations.length === 0
        ? <div className="empty-state"><h3>No complete outfit matches the selected occasion, season, and formality.</h3>
          <p>Try adjusting the formality range or selecting a different context.</p></div>
        : <div className="recommendation-list">{result.response.recommendations.map((outfit, index) =>
          <RecommendationCard key={`${outfit.outfit_type}-${outfit.items.map(item => item.id).join('-')}`} outfit={outfit} rank={index + 1} />)}</div>}
    </section>}
  </main>;
}
