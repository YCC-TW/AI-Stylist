import { useEffect, useRef, useState } from 'react';
import { clothingItems, errorMessage } from '../api/clothingItems';
import { ClothingCard } from '../components/ClothingCard';
import { ClothingDetail } from '../components/ClothingDetail';
import { ClothingForm } from '../components/ClothingForm';
import type { ClothingItem, ClothingMetadata } from '../types/clothing';

type View = { kind: 'wardrobe' | 'add' } | { kind: 'detail' | 'edit'; item: ClothingItem };

export function WardrobePage() {
  const [items, setItems] = useState<ClothingItem[]>([]);
  const [view, setView] = useState<View>({ kind: 'wardrobe' });
  const [loading, setLoading] = useState(true);
  const [opening, setOpening] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [retry, setRetry] = useState(0);
  const main = useRef<HTMLElement>(null);

  useEffect(() => {
    let active = true;
    setLoading(true); setError('');
    clothingItems.list().then(result => { if (active) setItems(result); })
      .catch(error => { if (active) setError(errorMessage(error)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [retry]);

  useEffect(() => { main.current?.querySelector('h1')?.focus(); }, [view.kind]);

  function updateItem(item: ClothingItem) {
    setItems(current => current.map(existing => existing.id === item.id ? item : existing));
    setView({ kind: 'detail', item });
  }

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
      const created = await clothingItems.create(metadata, image);
      setItems(current => [...current, created]);
      setView({ kind: 'wardrobe' }); setNotice('Clothing added.');
    }
  }

  return <>
    <header className="site-header"><span className="brand">AI Stylist</span><span>Your personal wardrobe</span></header>
    <main ref={main}>
      {notice && <p role="status" className="notice">{notice}</p>}
      {view.kind === 'wardrobe' && <>
        <div className="page-heading"><div><p className="eyebrow">A place for what you own</p><h1 tabIndex={-1}>My Wardrobe</h1></div><button disabled={loading || opening || Boolean(error)} onClick={() => { setNotice(''); setView({ kind: 'add' }); }}>+ Add Clothing</button></div>
        {loading ? <p role="status">Loading wardrobe…</p> : <>
          {error && <div className="error" role="alert">{error} <button className="secondary" onClick={() => setRetry(value => value + 1)}>Retry</button></div>}
          {opening && <p role="status">Loading clothing details…</p>}
          {!error && !items.length && <div className="empty-state"><h2>Your wardrobe is empty.</h2><p>Add your first clothing item.</p></div>}
          <div className="wardrobe-grid" aria-busy={opening}>{items.map(item => <ClothingCard key={item.id} item={item} onOpen={openItem} />)}</div>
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
        }} />}
    </main>
    <footer>AI Stylist · Single-user local prototype</footer>
  </>;
}
