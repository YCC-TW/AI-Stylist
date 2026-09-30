import { useEffect, useRef, useState } from 'react';
import { clothingItems, errorMessage } from '../api/clothingItems';
import { ClothingCard } from '../components/ClothingCard';
import { ClothingDetail } from '../components/ClothingDetail';
import { ClothingForm } from '../components/ClothingForm';
import { WardrobeFilters } from '../components/WardrobeFilters';
import type { ClothingItem, ClothingMetadata, ClothingQuery } from '../types/clothing';

type View = { kind: 'wardrobe' | 'add' } | { kind: 'detail' | 'edit'; item: ClothingItem };

export function WardrobePage() {
  const [items, setItems] = useState<ClothingItem[]>([]);
  const [view, setView] = useState<View>({ kind: 'wardrobe' });
  const [loading, setLoading] = useState(true);
  const [opening, setOpening] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [retry, setRetry] = useState(0);
  const [query, setQuery] = useState<ClothingQuery>({});
  const [wardrobeEmpty, setWardrobeEmpty] = useState(false);
  const [filterVersion, setFilterVersion] = useState(0);
  const main = useRef<HTMLElement>(null);

  useEffect(() => {
    let active = true;
    setLoading(true); setError('');
    async function load() {
      const result = await clothingItems.list(query);
      if (!active) return;
      const hasFilters = Boolean(query.q?.trim() || query.category || query.color || query.season || query.occasion || query.formality_min || query.formality_max);
      // Only an empty filtered result needs a second request to distinguish
      // an empty wardrobe from no matches. No filtering rules live in React.
      const empty = result.length === 0 && (!hasFilters || (await clothingItems.list()).length === 0);
      if (active) { setItems(result); setWardrobeEmpty(empty); }
    }
    load()
      .catch(error => { if (active) setError(errorMessage(error)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [retry, query]);

  useEffect(() => { main.current?.querySelector('h1')?.focus(); }, [view.kind]);

  function updateItem(item: ClothingItem) {
    setView({ kind: 'detail', item });
    refresh();
  }

  function refresh() { setLoading(true); setRetry(value => value + 1); }
  function applyQuery(next: ClothingQuery) { setLoading(true); setQuery(next); setNotice(''); }
  function clearFilters() { setFilterVersion(value => value + 1); applyQuery({}); }

  async function openItem(id: number) {
    if (opening) return;
    setOpening(true); setError(''); setNotice('');
    try { setView({ kind: 'detail', item: await clothingItems.get(id) }); }
    catch (error) { setError(errorMessage(error)); }
    finally { setOpening(false); }
  }

  async function save(metadata: ClothingMetadata, image?: File) {
    if (view.kind === 'edit') {
      updateItem(await clothingItems.update(view.item.id, metadata));
      setNotice('Clothing updated.');
    } else {
      if (!image) throw new Error('Choose an image.');
      await clothingItems.create(metadata, image);
      setView({ kind: 'wardrobe' }); setNotice('Clothing added.');
      refresh();
    }
  }

  return <>
    <header className="site-header"><span className="brand">AI Stylist</span><span>Your personal wardrobe</span></header>
    <main ref={main}>
      {notice && <p role="status" className="notice">{notice}</p>}
      {error && <div className="error" role="alert">{error} <button className="secondary" onClick={refresh}>Retry</button></div>}
      {view.kind === 'wardrobe' && <>
        <div className="page-heading"><div><p className="eyebrow">A place for what you own</p><h1 tabIndex={-1}>My Wardrobe</h1></div><button disabled={loading || opening || Boolean(error)} onClick={() => { setNotice(''); setView({ kind: 'add' }); }}>+ Add Clothing</button></div>
        <WardrobeFilters key={filterVersion} applied={query} onApply={applyQuery} onClear={clearFilters} disabled={opening} />
        {loading ? <p role="status">Loading wardrobe…</p> : <>
          {opening && <p role="status">Loading clothing details…</p>}
          {!error && !items.length && <div className="empty-state">{wardrobeEmpty
            ? <><h2>Your wardrobe is empty.</h2><p>Add your first clothing item.</p></>
            : <><h2>No clothing matches the current filters.</h2><button className="secondary" onClick={clearFilters}>Show all clothing</button></>}
          </div>}
          {!error && <div className="wardrobe-grid" aria-busy={opening}>{items.map(item => <ClothingCard key={item.id} item={item} onOpen={openItem} />)}</div>}
        </>}
      </>}
      {(view.kind === 'add' || view.kind === 'edit') && <ClothingForm
        key={view.kind === 'edit' ? view.item.id : 'new'} item={view.kind === 'edit' ? view.item : undefined}
        onSave={save} onCancel={() => setView(view.kind === 'edit' ? { kind: 'detail', item: view.item } : { kind: 'wardrobe' })} />}
      {view.kind === 'detail' && <ClothingDetail key={view.item.id} item={view.item}
        onBack={() => { setNotice(''); setView({ kind: 'wardrobe' }); }}
        onEdit={() => { setNotice(''); setView({ kind: 'edit', item: view.item }); }}
        onUpdated={updateItem} onDeleted={id => {
          setItems(current => current.filter(item => item.id !== id));
          setView({ kind: 'wardrobe' }); setNotice('Clothing deleted.');
          refresh();
        }} />}
    </main>
    <footer>AI Stylist · Single-user local prototype</footer>
  </>;
}
