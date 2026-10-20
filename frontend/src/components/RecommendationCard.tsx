import { useId } from 'react';
import { formalityLabels, label } from '../types/clothing';
import type { OutfitRecommendation } from '../types/recommendation';
import { ClothingImage } from './ClothingImage';

export function RecommendationCard({ outfit, rank, explanation }: {
  outfit: OutfitRecommendation; rank: number; explanation?: string;
}) {
  const headingId = useId();
  const breakdown = outfit.score_breakdown;
  const components = [
    ['Formality fit', breakdown.formality_fit],
    ['Preferred colors', breakdown.preferred_colors],
    ['Disliked colors', breakdown.disliked_colors],
    ['Color harmony', breakdown.color_harmony],
  ] as const;
  const signed = (value: number) => value > 0 ? `+${value}` : String(value);

  return <article className="panel recommendation-card" aria-labelledby={headingId}>
    <div className="page-heading">
      <h3 id={headingId}>#{rank} · {label(outfit.outfit_type)}</h3>
      <p className="outfit-score">Score: <strong>{outfit.score}</strong></p>
    </div>
    <ul className={`outfit-items outfit-items-${outfit.outfit_type}`}>
      {outfit.items.map(item => <li className="outfit-item" key={item.id}>
        <ClothingImage item={item} />
        <div className="card-copy">
          <h4>{item.name}</h4>
          <span>{label(item.category)} · {label(item.primary_color)}</span>
          <span className="badge">{item.formality_level} - {formalityLabels[item.formality_level]}</span>
        </div>
      </li>)}
    </ul>
    {explanation && <div className="outfit-explanation">
      <h4>Why AI Stylist recommends this outfit</h4>
      <p>{explanation}</p>
    </div>}
    <h4>Score breakdown</h4>
    <dl className="score-breakdown" aria-label="Score breakdown">
      {components.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{signed(value)}</dd></div>)}
      <div><dt>Total</dt><dd>{breakdown.total}</dd></div>
    </dl>
  </article>;
}
