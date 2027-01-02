import { useState } from "react";
import type { Settings as SettingsData } from "../storage";

export function Settings({
  settings,
  onSave,
}: {
  settings: SettingsData;
  onSave: (s: SettingsData) => void;
}) {
  const [backendUrl, setBackendUrl] = useState(settings.backendUrl);
  const [anthropicKey, setAnthropicKey] = useState(settings.anthropicKey);
  const [model, setModel] = useState(settings.model);
  const [saved, setSaved] = useState(false);

  function save(event: React.FormEvent) {
    event.preventDefault();
    onSave({ backendUrl: backendUrl.trim().replace(/\/$/, ""), anthropicKey: anthropicKey.trim(), model: model.trim() });
    setSaved(true);
    setTimeout(() => setSaved(false), 1500);
  }

  return (
    <form className="settings" onSubmit={save}>
      <label htmlFor="backendUrl">Backend URL</label>
      <input id="backendUrl" type="text" value={backendUrl}
             onChange={(e) => setBackendUrl(e.target.value)} />

      <label htmlFor="apiKey">Anthropic API key <span className="muted">(optional)</span></label>
      <input id="apiKey" type="password" value={anthropicKey} placeholder="sk-ant-…  (leave blank for the free demo)"
             onChange={(e) => setAnthropicKey(e.target.value)} autoComplete="off" />
      <p className="hint">
        With no key, the team runs a free, deterministic demo. Add your own key
        to run the real model — it's stored only in this browser and sent straight
        to the backend for your runs.
      </p>

      <label htmlFor="model">Model</label>
      <input id="model" type="text" value={model}
             onChange={(e) => setModel(e.target.value)} />

      <button type="submit">{saved ? "Saved ✓" : "Save settings"}</button>
    </form>
  );
}
