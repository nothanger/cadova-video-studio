import { useEffect, useRef, useState } from "react";

export type Catalog = {
  default: string;
  ready: boolean;
  models: Record<string, boolean>;
  device: string;
};
const defaults = {
  model: "",
  threshold: -35,
  minimum: 0.4,
  adaptive: true,
  margin: 160,
};
type Settings = typeof defaults;
export function usePreferences() {
  const [values, set] = useState<Settings>(() => {
    try {
      return {
        ...defaults,
        ...JSON.parse(localStorage.getItem("studio-settings") || "{}"),
      };
    } catch {
      return defaults;
    }
  });
  useEffect(() => {
    try {
      localStorage.setItem("studio-settings", JSON.stringify(values));
    } catch {
      /* Session privée. */
    }
  }, [values]);
  return { values, set };
}
export function Preferences({
  catalog,
  values,
  set,
  install,
  busy,
}: {
  catalog?: Catalog;
  install: (name: string) => void;
  busy: boolean;
  values: Settings;
  set: (v: Settings) => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const selected = values.model || catalog?.default || "tiny";
  const available = values.model ? catalog?.models[selected] : catalog?.ready;
  return (
    <>
      <button onClick={() => ref.current?.showModal()}>Paramètres</button>
      <dialog ref={ref} className="settings">
        <section>
          <h3>Paramètres du studio</h3>
          <div className="space" />
          <button onClick={() => ref.current?.close()}>Fermer</button>
        </section>
        <fieldset disabled={busy}>
          <h3>Transcription</h3>
          <label>
            Modèle Whisper
            <select
              value={values.model}
              onChange={(e) => set({ ...values, model: e.target.value })}
            >
              <option value="">Défaut · {catalog?.default}</option>
              {Object.entries(catalog?.models || {}).map(([name, ok]) => (
                <option key={name} value={name}>
                  {name} {ok ? "✓" : ""}
                </option>
              ))}
            </select>
          </label>
          <p>
            Moteur · {catalog?.device || "auto"} ·{" "}
            {available ? "Modèle disponible" : "Modèle absent"}
          </p>
          {!available && catalog && Object.hasOwn(catalog.models, selected) && (
            <button
              onClick={() => {
                if (
                  confirm(
                    "Télécharger " +
                      selected +
                      " depuis Hugging Face ? Les grands modèles peuvent occuper plusieurs Go.",
                  )
                ) {
                  ref.current?.close();
                  install(selected);
                }
              }}
            >
              Télécharger {selected}
            </button>
          )}
          <h3>Silences</h3>
          <label>
            Seuil automatique
            <input
              type="checkbox"
              checked={values.adaptive}
              onChange={(e) => set({ ...values, adaptive: e.target.checked })}
            />
          </label>
          <label>
            Seuil (dB)
            <input
              type="number"
              disabled={values.adaptive}
              min={-80}
              max={-10}
              value={values.threshold}
              onChange={(e) => set({ ...values, threshold: +e.target.value })}
            />
          </label>
          <label>
            Durée minimale (s)
            <input
              type="number"
              step={0.1}
              min={0.1}
              max={5}
              value={values.minimum}
              onChange={(e) => set({ ...values, minimum: +e.target.value })}
            />
          </label>
          <label>
            Marge de respiration (ms)
            <input
              type="number"
              min={0}
              max={1000}
              value={values.margin}
              onChange={(e) => set({ ...values, margin: +e.target.value })}
            />
          </label>
          <button onClick={() => set(defaults)}>Réinitialiser</button>
        </fieldset>
        <p>Les réglages sont enregistrés dans ce navigateur.</p>
      </dialog>
    </>
  );
}
