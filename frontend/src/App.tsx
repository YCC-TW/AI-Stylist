import { useState } from 'react';
import { WardrobePage } from './pages/WardrobePage';
import { PreferencesPage } from './pages/PreferencesPage';

export default function App() {
  const [section, setSection] = useState<'wardrobe' | 'preferences'>('wardrobe');
  const [savingPreferences, setSavingPreferences] = useState(false);
  return <>
    <header className="site-header"><span className="brand">AI Stylist</span><span>Your personal wardrobe</span></header>
    <nav className="section-nav" aria-label="Main navigation">
      <button className={section === 'wardrobe' ? '' : 'secondary'} aria-current={section === 'wardrobe' ? 'page' : undefined}
        disabled={savingPreferences} onClick={() => setSection('wardrobe')}>My Wardrobe</button>
      <button className={section === 'preferences' ? '' : 'secondary'} aria-current={section === 'preferences' ? 'page' : undefined}
        disabled={savingPreferences} onClick={() => setSection('preferences')}>Preferences</button>
    </nav>
    {/* Keep wardrobe filters, detail views, and drafts intact while visiting preferences. */}
    <div hidden={section !== 'wardrobe'}><WardrobePage /></div>
    {section === 'preferences' && <PreferencesPage onBusyChange={setSavingPreferences} />}
    <footer>AI Stylist · Single-user local prototype</footer>
  </>;
}
