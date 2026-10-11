import { useState } from 'react';
import { WardrobePage } from './pages/WardrobePage';
import { PreferencesPage } from './pages/PreferencesPage';
import { RecommendationsPage } from './pages/RecommendationsPage';

export default function App() {
  const [section, setSection] = useState<'wardrobe' | 'preferences' | 'recommendations'>('wardrobe');
  const [savingPreferences, setSavingPreferences] = useState(false);
  return <>
    <header className="site-header"><span className="brand">AI Stylist</span><span>Your personal wardrobe</span></header>
    <nav className="section-nav" aria-label="Main navigation">
      <button className={section === 'wardrobe' ? '' : 'secondary'} aria-current={section === 'wardrobe' ? 'page' : undefined}
        disabled={savingPreferences} onClick={() => setSection('wardrobe')}>My Wardrobe</button>
      <button className={section === 'preferences' ? '' : 'secondary'} aria-current={section === 'preferences' ? 'page' : undefined}
        disabled={savingPreferences} onClick={() => setSection('preferences')}>Preferences</button>
      <button className={section === 'recommendations' ? '' : 'secondary'} aria-current={section === 'recommendations' ? 'page' : undefined}
        disabled={savingPreferences} onClick={() => setSection('recommendations')}>Recommendations</button>
    </nav>
    {/* Keep wardrobe filters, detail views, and drafts intact while visiting other sections. */}
    <div hidden={section !== 'wardrobe'}><WardrobePage /></div>
    {section === 'preferences' && <PreferencesPage onBusyChange={setSavingPreferences} />}
    {section === 'recommendations' && <RecommendationsPage />}
    <footer>AI Stylist · Single-user local prototype</footer>
  </>;
}
