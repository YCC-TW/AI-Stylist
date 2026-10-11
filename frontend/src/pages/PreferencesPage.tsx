import { useEffect, useRef, useState } from 'react';
import { errorMessage } from '../api/client';
import { profileApi } from '../api/profile';
import { colors, label, occasions } from '../types/clothing';
import { emptyProfile, type UserProfileWrite } from '../types/profile';

function editable(profile: UserProfileWrite): UserProfileWrite {
  // Explicitly omit timestamps from GET/PUT responses on subsequent saves.
  return {
    preferred_colors: profile.preferred_colors, disliked_colors: profile.disliked_colors,
    common_occasions: profile.common_occasions, hair_color: profile.hair_color,
    eye_color: profile.eye_color, style_preferences: profile.style_preferences,
    design_preferences: profile.design_preferences,
  };
}

export function PreferencesPage({ onBusyChange }: { onBusyChange: (busy: boolean) => void }) {
  const [values, setValues] = useState<UserProfileWrite>(emptyProfile);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [saveError, setSaveError] = useState('');
  const [missing, setMissing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [retry, setRetry] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    let active = true;
    setLoading(true); setLoadError('');
    profileApi.get()
      .then(profile => {
        if (active) { setValues(profile ? editable(profile) : emptyProfile()); setMissing(profile === null); }
      })
      .catch(error => { if (active) setLoadError(errorMessage(error)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [retry]);

  useEffect(() => { heading.current?.focus(); }, []);

  function change<K extends keyof UserProfileWrite>(field: K, value: UserProfileWrite[K]) {
    setValues(current => ({ ...current, [field]: value }));
    setSaved(false); setSaveError('');
  }

  const overlap = values.preferred_colors.filter(color => values.disliked_colors.includes(color));
  const conflict = overlap.length ? `Colors cannot be both preferred and disliked: ${overlap.map(label).join(', ')}.` : '';

  async function save(event: React.SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || conflict) return;
    setSaving(true); onBusyChange(true); setSaveError(''); setSaved(false);
    const text = (value: string | null) => value?.trim() || null;
    try {
      const result = await profileApi.save({
        ...editable(values), hair_color: text(values.hair_color), eye_color: text(values.eye_color),
        style_preferences: text(values.style_preferences), design_preferences: text(values.design_preferences),
      });
      setValues(editable(result)); setMissing(false); setSaved(true);
    } catch (error) { setSaveError(errorMessage(error)); }
    finally { setSaving(false); onBusyChange(false); }
  }

  return <main>
    <section className="panel form-panel">
      <h1 tabIndex={-1} ref={heading}>Preferences</h1>
      <p>Tell us what you like. All fields are optional. Saved color preferences help rank outfits in Recommendations.</p>
      {loading ? <p role="status">Loading preferences…</p> : loadError
        ? <div role="alert" className="error">{loadError} <button className="secondary" onClick={() => setRetry(value => value + 1)}>Retry</button></div>
        : <>
          {missing && <p className="notice">No profile has been created yet. Save your preferences to get started.</p>}
          {saved && <p role="status" className="notice">Preferences saved.</p>}
          {saveError && <p role="alert" className="error">{saveError}</p>}
          <form onSubmit={save}>
            <fieldset className="form-fields" disabled={saving} aria-label="Profile preferences">
              {(['preferred_colors', 'disliked_colors'] as const).map(field => <fieldset className="choices" key={field}>
                <legend>{field === 'preferred_colors' ? 'Preferred Colors' : 'Disliked Colors'}</legend>
                {colors.map(color => <label key={color}><input type="checkbox" checked={values[field].includes(color)}
                  onChange={event => change(field, event.target.checked ? [...values[field], color] : values[field].filter(value => value !== color))} />{label(color)}</label>)}
              </fieldset>)}
              {conflict && <p role="alert" className="error">{conflict}</p>}
              <fieldset className="choices"><legend>Common Occasions</legend>
                {occasions.map(occasion => <label key={occasion}><input type="checkbox" checked={values.common_occasions.includes(occasion)}
                  onChange={event => change('common_occasions', event.target.checked ? [...values.common_occasions, occasion] : values.common_occasions.filter(value => value !== occasion))} />{label(occasion)}</label>)}
              </fieldset>
              <div className="form-row">
                <label>Hair Color<input maxLength={100} value={values.hair_color ?? ''} onChange={event => change('hair_color', event.target.value)} /></label>
                <label>Eye Color<input maxLength={100} value={values.eye_color ?? ''} onChange={event => change('eye_color', event.target.value)} /></label>
              </div>
              <label>Style Preferences<textarea rows={3} value={values.style_preferences ?? ''} onChange={event => change('style_preferences', event.target.value)} /></label>
              <label>Design Preferences<textarea rows={3} value={values.design_preferences ?? ''} onChange={event => change('design_preferences', event.target.value)} /></label>
              <div className="actions"><button disabled={Boolean(conflict)}>{saving ? 'Saving…' : 'Save Preferences'}</button></div>
            </fieldset>
          </form>
        </>}
    </section>
  </main>;
}
