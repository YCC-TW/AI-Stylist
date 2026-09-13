import { useState, type FormEvent } from 'react';
import { errorMessage } from '../api/clothingItems';
import { categories, colors, seasons, occasions, formalityLabels, label, type ClothingMetadata, type ClothingItem } from '../types/clothing';

interface Props {
  item?: ClothingItem;
  onSave: (metadata: ClothingMetadata, image?: File) => Promise<void>;
  onCancel: () => void;
}

export function ClothingForm({ item, onSave, onCancel }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [image, setImage] = useState<File>();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = new FormData(event.currentTarget);
    const metadata: ClothingMetadata = {
      name: String(form.get('name')).trim(),
      category: form.get('category') as ClothingMetadata['category'],
      subcategory: String(form.get('subcategory')).trim() || null,
      primary_color: form.get('primary_color') as ClothingMetadata['primary_color'],
      secondary_color: form.get('secondary_color') as ClothingMetadata['secondary_color'] || null,
      formality_level: Number(form.get('formality_level')) as ClothingMetadata['formality_level'],
      seasons: form.getAll('seasons') as ClothingMetadata['seasons'],
      occasions: form.getAll('occasions') as ClothingMetadata['occasions'],
      notes: String(form.get('notes')) || null,
    };
    if (!metadata.name || !metadata.seasons.length || !metadata.occasions.length) {
      setError('Enter a name and choose at least one season and one occasion.');
      return;
    }
    if (!item && (!image || !image.size)) {
      setError('Choose an image for your clothing item.');
      return;
    }
    setError('');
    setBusy(true);
    try { await onSave(metadata, image); }
    catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }

  return <section className="panel form-panel">
    <h1 tabIndex={-1}>{item ? 'Edit Clothing' : 'Add Clothing'}</h1>
    <p>Required fields are marked *. Choose at least one season and occasion.</p>
    <form onSubmit={submit} aria-busy={busy}>
      <fieldset disabled={busy} className="form-fields">
        {!item && <div><label>Image *<input type="file" name="image" accept="image/jpeg,image/png,image/webp" required aria-describedby="image-help" onChange={event => setImage(event.target.files?.[0])} /></label><small id="image-help">JPEG, PNG, or WebP. Default backend limit: 10 MB.</small></div>}
        <label>Name *<input name="name" defaultValue={item?.name} maxLength={100} required /></label>
        <div className="form-row">
          <label>Category *<select name="category" defaultValue={item?.category || ''} required><option value="" disabled>Choose category</option>{categories.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
          <label>Subcategory<input name="subcategory" defaultValue={item?.subcategory || ''} maxLength={100} /></label>
        </div>
        <div className="form-row">
          <label>Primary color *<select name="primary_color" defaultValue={item?.primary_color || ''} required><option value="" disabled>Choose color</option>{colors.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
          <label>Secondary color<select name="secondary_color" defaultValue={item?.secondary_color || ''}><option value="">None</option>{colors.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
        </div>
        <label>Formality *<select name="formality_level" defaultValue={item?.formality_level || ''} required><option value="" disabled>Choose formality</option>{Object.entries(formalityLabels).map(([value, text]) => <option key={value} value={value}>{value} - {text}</option>)}</select></label>
        <fieldset className="choices"><legend>Seasons *</legend>{seasons.map(value => <label key={value}><input type="checkbox" name="seasons" value={value} defaultChecked={item?.seasons.includes(value)} />{label(value)}</label>)}</fieldset>
        <fieldset className="choices"><legend>Occasions *</legend>{occasions.map(value => <label key={value}><input type="checkbox" name="occasions" value={value} defaultChecked={item?.occasions.includes(value)} />{label(value)}</label>)}</fieldset>
        <label>Notes<textarea name="notes" rows={4} defaultValue={item?.notes || ''} /></label>
        {error && <p role="alert" className="error">{error}</p>}
        <div className="actions"><button type="submit">{busy ? 'Saving…' : 'Save Clothing'}</button><button type="button" className="secondary" onClick={onCancel}>Cancel</button></div>
      </fieldset>
    </form>
  </section>;
}
