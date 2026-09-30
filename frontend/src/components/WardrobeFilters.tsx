import { useState, type FormEvent } from 'react';
import { categories, colors, seasons, occasions, formalityLabels, label, type ClothingQuery } from '../types/clothing';

interface Props {
  applied: ClothingQuery;
  onApply: (query: ClothingQuery) => void;
  onClear: () => void;
  disabled: boolean;
}

export function WardrobeFilters({ applied, onApply, onClear, disabled }: Props) {
  const [draft, setDraft] = useState<ClothingQuery>(applied);
  const [error, setError] = useState('');
  function change(field: keyof ClothingQuery, value: string) {
    const normalized = value === '' ? undefined : field.startsWith('formality_') ? Number(value) : value;
    setDraft(current => ({ ...current, [field]: normalized }));
    setError('');
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (draft.formality_min && draft.formality_max && draft.formality_min > draft.formality_max) {
      setError('Minimum formality must not exceed maximum formality.');
      return;
    }
    setError('');
    onApply({ ...draft, q: draft.q?.trim() || undefined });
  }
  return <form className="filter-panel" aria-label="Wardrobe search and filters" onSubmit={submit}>
    <fieldset disabled={disabled}>
      <label>Search wardrobe<input type="search" placeholder="Search name, subcategory, or notes" value={draft.q || ''} onChange={event => change('q', event.target.value)} /></label>
      <div className="filter-grid">
        {([
          ['category', 'Category', categories], ['color', 'Color', colors],
          ['season', 'Season', seasons], ['occasion', 'Occasion', occasions],
        ] as const).map(([field, text, values]) => <label key={field}>{text}
          <select value={draft[field] || ''} onChange={event => change(field, event.target.value)}>
            <option value="">All</option>{values.map(value => <option key={value} value={value}>{label(value)}</option>)}
          </select>
        </label>)}
        {(['formality_min', 'formality_max'] as const).map(field => <label key={field}>
          {field === 'formality_min' ? 'Minimum formality' : 'Maximum formality'}
          <select value={draft[field] || ''} onChange={event => change(field, event.target.value)}>
            <option value="">Any</option>{Object.entries(formalityLabels).map(([value, text]) => <option key={value} value={value}>{value} - {text}</option>)}
          </select>
        </label>)}
        <label>Sort by<select value={draft.sort_by || 'created_at'} onChange={event => change('sort_by', event.target.value)}>
          <option value="created_at">Date added</option><option value="updated_at">Last updated</option><option value="name">Name</option><option value="formality_level">Formality</option>
        </select></label>
        <label>Sort direction<select value={draft.sort_order || 'desc'} onChange={event => change('sort_order', event.target.value)}>
          <option value="desc">Descending</option><option value="asc">Ascending</option>
        </select></label>
      </div>
      {error && <p role="alert" className="error">{error}</p>}
      <div className="actions"><button type="submit">Apply</button><button type="button" className="secondary" onClick={() => { setDraft({}); setError(''); onClear(); }}>Clear Filters</button></div>
      <small>Choose filters, then Apply. Clear Filters also restores newest-first sorting.</small>
    </fieldset>
  </form>;
}
