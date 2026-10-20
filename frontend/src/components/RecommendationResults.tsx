import { useId } from 'react';
import { label } from '../types/clothing';
import type { RecommendationRequest, RecommendationResponse } from '../types/recommendation';
import type { OutfitExplanation } from '../types/aiRecommendation';
import { RecommendationCard } from './RecommendationCard';

export function RecommendationResults({ context, response, explanations = [] }: {
  context: RecommendationRequest; response: RecommendationResponse;
  explanations?: OutfitExplanation[];
}) {
  const headingId = useId();
  const explanationsByRank = new Map(explanations.map(entry => [entry.rank, entry.explanation]));
  return <section aria-labelledby={headingId}>
    <h2 id={headingId}>Ranked outfits</h2>
    <p role="status">{response.recommendations.length} recommendation{response.recommendations.length === 1 ? '' : 's'} returned.</p>
    <div className="recommendation-summary">
      <h3>Request summary</h3>
      <p>{label(context.occasion)} · {label(context.season)} · Formality {context.formality_min}–{context.formality_max} · Up to {context.limit} outfits</p>
      <p>Eligible items: {response.eligible_item_count} · Candidate outfits: {response.candidate_count}</p>
      <p>{response.profile_applied ? 'Saved profile available for color scoring.' : 'No saved color preferences were applied.'}</p>
    </div>
    {response.recommendations.length === 0
      ? <div className="empty-state"><h3>No complete outfit matches the selected occasion, season, and formality.</h3>
        <p>Try adjusting the formality range or selecting a different context.</p></div>
      : <div className="recommendation-list">{response.recommendations.map((outfit, index) =>
        <RecommendationCard key={`${outfit.outfit_type}-${outfit.items.map(item => item.id).join('-')}`}
          outfit={outfit} rank={index + 1} explanation={explanationsByRank.get(index + 1)} />)}</div>}
  </section>;
}
