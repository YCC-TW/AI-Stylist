import { useState, type FormEvent } from 'react';
import { clothingItems, errorMessage } from '../api/clothingItems';
import { formalityLabels, label, type ClothingItem } from '../types/clothing';
import { ClothingImage } from './ClothingImage';

interface Props {
  item: ClothingItem;
  onEdit: () => void;
  onBack: () => void;
  onUpdated: (item: ClothingItem) => void;
  onDeleted: (id: number) => void;
}

export function ClothingDetail({ item, onEdit, onBack, onUpdated, onDeleted }: Props) {
  const [action, setAction] = useState<'replace' | 'delete' | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [image, setImage] = useState<File>();

  async function replace(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (!image || !image.size) { setError('Choose a replacement image.'); return; }
    setBusy(true); setError(''); setNotice('');
    try {
      onUpdated(await clothingItems.replaceImage(item.id, image));
      setAction(null); setImage(undefined); setNotice('Image replaced.');
    } catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }

  async function remove() {
    if (busy) return;
    setBusy(true); setError(''); setNotice('');
    try { await clothingItems.remove(item.id); onDeleted(item.id); }
    catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }

  function choose(next: typeof action) {
    if (next !== action) setImage(undefined);
    setAction(next); setError(''); setNotice('');
  }
  const details = [
    ['Category', label(item.category)], ['Subcategory', item.subcategory || '—'],
    ['Primary color', label(item.primary_color)], ['Secondary color', item.secondary_color ? label(item.secondary_color) : '—'],
    ['Formality', `${item.formality_level} - ${formalityLabels[item.formality_level]}`],
    ['Seasons', item.seasons.map(label).join(', ')], ['Occasions', item.occasions.map(label).join(', ')],
    ['Notes', item.notes || '—'],
  ];

  return <section className="panel" aria-busy={busy}>
    <button className="secondary" onClick={onBack} disabled={busy}>← Back to Wardrobe</button>
    <h1 tabIndex={-1}>{item.name}</h1>
    <div className="detail-layout"><ClothingImage item={item} /><div>
      <dl>{details.map(([term, value]) => <div key={term}><dt>{term}</dt><dd>{value}</dd></div>)}</dl>
      <div className="actions"><button onClick={onEdit} disabled={busy}>Edit</button><button className="secondary" onClick={() => choose('replace')} disabled={busy}>Replace Image</button><button className="danger" onClick={() => choose('delete')} disabled={busy}>Delete</button></div>
      {action === 'replace' && <form className="action-panel" onSubmit={replace}>
        <label>New image *<input type="file" name="image" accept="image/jpeg,image/png,image/webp" required disabled={busy} onChange={event => setImage(event.target.files?.[0])} /></label>
        <small>JPEG, PNG, or WebP. Default backend limit: 10 MB.</small>
        <div className="actions"><button disabled={busy}>{busy ? 'Replacing…' : 'Save Image'}</button><button type="button" className="secondary" disabled={busy} onClick={() => choose(null)}>Cancel</button></div>
      </form>}
      {action === 'delete' && <div className="action-panel">
        <p>Delete {item.name}? This permanently removes the item and its image.</p>
        <div className="actions"><button className="danger" disabled={busy} onClick={remove}>{busy ? 'Deleting…' : 'Confirm Delete'}</button><button className="secondary" disabled={busy} onClick={() => choose(null)}>Cancel</button></div>
      </div>}
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
    </div></div>
  </section>;
}
