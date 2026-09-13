import { formalityLabels, label, type ClothingItem } from '../types/clothing';
import { ClothingImage } from './ClothingImage';

export function ClothingCard({ item, onOpen }: { item: ClothingItem; onOpen: (id: number) => void }) {
  return <button className="clothing-card" onClick={() => onOpen(item.id)} aria-label={`View ${item.name}`}>
    <ClothingImage item={item} />
    <span className="card-copy">
      <strong>{item.name}</strong>
      <span>{label(item.category)} · {label(item.primary_color)}</span>
      <span className="badge">{formalityLabels[item.formality_level]}</span>
    </span>
  </button>;
}
