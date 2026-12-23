import { lazy, Suspense } from "react";
import { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers,
  Plus,
  Download,
  Film,
  AudioLines,
  Scissors,
  Captions,
  Undo2,
  ArrowLeft,
  ArrowRight,
  FolderPlus,
  Clapperboard,
} from "lucide-react";
type Range = [number, number];
type Media = {
  file: string;
  name: string;
  duration: number;
  video: string;
  audio: boolean;
  ranges: Range[];
  review?: {
    summary: string;
    keep: { start: number; end: number; reason: string }[];
  };
  enhanced?: boolean;
  threshold?: number;
  sounds?: Range[];
  scenes?: number[];
  words: [number, number, string][];
};
type Project = {
  id: string;
  name: string;
  media: Media[];
  busy: boolean;
  status: string;
  render?: string;
  styled?: string;
  style?: { title: string; captions: boolean; transitions: boolean };
  redo?: unknown[];
  history?: unknown[];
};
const time = (ms: number) => (ms / 1000).toFixed(2) + " s";
async function api(url = "/api", body?: unknown) {
  const r = await fetch(
    url,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "X-Cadova": "1",
            ...(body instanceof FormData
              ? {}
              : { "Content-Type": "application/json" }),
          },
          body: body instanceof FormData ? body : JSON.stringify(body),
        },
  );
  if (!r.ok) {
    const msg = (await r.json()).detail;
    throw Error(typeof msg === "string" ? msg : "Données invalides");
  }
  return r.json();
}
const Motion = lazy(() => import("./Motion"));
function Studio() {
  const [motion, showMotion] = useState(false);
  const [all, set] = useState<Project[]>([]),
    [pid, choose] = useState(""),
    [mid, select] = useState(""),
    [err, error] = useState(""),
    [loading, load] = useState(""),
    [playing, play] = useState(false);
  const [model, setModel] = useState(""),
    [threshold, setThreshold] = useState(-35),
    [minimum, setMinimum] = useState(0.4);
  const [adaptive, auto] = useState(true),
    [margin, pad] = useState(160),
    [listen, setListen] = useState("");
  const [catalog, setCatalog] = useState<{
    default: string;
    ready: boolean;
    models: Record<string, boolean>;
  }>();
  const [wordPage, pageWords] = useState(0);
  useEffect(() => {
    pageWords(0);
  }, [mid, pid]);
  const pendingSeek = useRef<number | null>(null);
  const player = useRef<HTMLVideoElement>(null);
  const p = all.find((x) => x.id === pid) || all[0],
    m = p?.media.find((x) => x.file === mid) || p?.media[0];
  const url = "/api/" + p?.id,
    busy = !!loading || p?.busy;
  async function sync() {
    try {
      set(await api());
      setCatalog(await api("/api/models"));
    } catch (e) {
      error(String(e));
    }
  }
  useEffect(() => {
    sync();
  }, []);
  useEffect(() => {
    if (all.some((x) => x.busy)) {
      let active = true;
      const t = setTimeout(async () => {
        try {
          const state = await api("/api/status");
          if (!active) return;
          if (all.some((x) => x.busy && !state[x.id]?.busy)) await sync();
          else set(all.map((x) => ({ ...x, ...state[x.id] })));
        } catch {
          await sync();
        }
      }, 900);
      return () => {
        active = false;
        clearTimeout(t);
      };
    }
  }, [all]);
  async function perform(task: () => Promise<void>, label = "Enregistrement…") {
    error("");
    player.current?.pause();
    load(label);
    play(false);
    try {
      await task();
      await sync();
    } catch (e) {
      error(String(e));
    } finally {
      load("");
    }
  }
  function create() {
    const name = prompt("Nom du projet")?.trim();
    if (name) perform(async () => choose((await api("/api", { name })).id));
  }
  function edit(action: string, body: unknown = null) {
    const params = new URLSearchParams();
    if ((action === "speech" || action === "install") && model)
      params.set("model", model);
    if (action === "detect") {
      params.set("adaptive", String(adaptive));
      params.set("margin", String(margin));
      params.set("threshold", String(threshold));
      params.set("minimum", String(minimum));
    }
    perform(() =>
      api(url + "/" + m.file + "/" + action + "?" + params.toString(), body),
    );
  }
  const preview = useRef<HTMLDialogElement>(null);
  function split(markers: number[]) {
    const ranges = m.ranges.flatMap(([a, b]) => {
      const points = [a, ...markers.filter((t) => a < t && t < b), b];
      return points.slice(1).map((end, i) => [points[i], end]);
    });
    if (ranges.length === m.ranges.length) {
      error("Place le curseur à l’intérieur d’un extrait à couper.");
      return;
    }
    edit("cut", ranges);
  }
  const total =
    p?.media.flatMap((x) => x.ranges).reduce((s, [a, b]) => s + b - a, 0) || 0;
  const restore = useRef<HTMLInputElement>(null);
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <header>
        <Layers color="#b4a1ff" />
        <strong>
          Cadova <small>Video Studio</small>
        </strong>
        <div className="space" />
        {p && (
          <select
            value={p.id}
            onChange={(e) => {
              choose(e.target.value);
              play(false);
              error("");
            }}
          >
            {all.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name}
              </option>
            ))}
          </select>
        )}
        <input
          ref={restore}
          type="file"
          accept=".zip"
          hidden
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file)
              perform(async () => {
                const data = new FormData();
                data.append("file", file);
                choose((await api("/api/restore", data)).id);
              }, "Restauration…");
          }}
        />
        <button disabled={busy} onClick={() => restore.current?.click()}>
          Restaurer un ZIP
        </button>
        {p && !busy && <a href={url + "/backup"}>Sauvegarder</a>}
        <button onClick={create}>
          <FolderPlus />
          Nouveau projet
        </button>
      </header>
      {!p ? (
        <center>
          <Clapperboard />
          <h1>Ton studio vidéo local</h1>
          <p>Crée un projet pour importer tes premières prises.</p>
          <button className="accent" onClick={create}>
            <Plus />
            Créer un projet
          </button>
        </center>
      ) : (
        <>
          <section>
            <h2>{p.name}</h2>
            <button
              disabled={busy}
              onClick={() => {
                const name = prompt("Renommer le projet", p.name)?.trim();
                if (name) perform(() => api(url + "/rename", { name }));
              }}
            >
              Renommer
            </button>
            <div className="space" />
            {total > 0 && !busy && (
              <>
                {p.media.some((x) => x.words.length > 0) && (
                  <a href={url + "/export/srt"}>Sous-titres SRT</a>
                )}
                <a href={url + "/export/otio"}>
                  <Download />
                  Exporter OTIO
                </a>
                {p.render ? (
                  <>
                    <button
                      onClick={() => {
                        player.current?.pause();
                        play(false);
                        preview.current?.showModal();
                      }}
                    >
                      Voir le montage
                    </button>
                    <button
                      onClick={() => {
                        player.current?.pause();
                        showMotion(true);
                      }}
                    >
                      Habillage
                    </button>
                    {motion && (
                      <Suspense fallback={<small>Chargement…</small>}>
                        <Motion
                          url={url}
                          version={p.render}
                          style={p.style}
                          close={() => showMotion(false)}
                          submit={(opts) => {
                            showMotion(false);
                            perform(() => api(url + "/animate", opts));
                          }}
                        />
                      </Suspense>
                    )}
                    {p.styled && (
                      <a href={url + "/movie/" + p.styled}>MP4 animé</a>
                    )}
                    <dialog
                      ref={preview}
                      onClose={(e) =>
                        e.currentTarget.querySelector("video")?.pause()
                      }
                    >
                      <section>
                        <h3>Montage · {time(total)}</h3>
                        <div className="space" />
                        <button onClick={() => preview.current?.close()}>
                          Fermer
                        </button>
                      </section>
                      <video
                        controls
                        preload="none"
                        src={url + "/movie/" + p.render}
                      />
                    </dialog>
                    <a
                      className="accent"
                      href={url + "/movie/" + p.render + "?download=true"}
                    >
                      <Download />
                      Télécharger MP4
                    </a>
                  </>
                ) : (
                  <button className="accent" onClick={() => edit("render")}>
                    <Film />
                    Créer le MP4
                  </button>
                )}
              </>
            )}
          </section>
          <main>
            <article>
              <h3>Médias · {p.media.length}</h3>
              <input
                hidden
                ref={input}
                type="file"
                multiple
                accept="audio/*,video/*"
                onChange={(e) => {
                  const files = Array.from(e.target.files || []);
                  e.target.value = "";
                  perform(async () => {
                    for (const f of files) {
                      load("Import · " + f.name);
                      const data = new FormData();
                      data.append("file", f);
                      await api(url + "/import", data);
                    }
                  });
                }}
              />
              <button
                className="add"
                disabled={busy}
                onClick={() => input.current?.click()}
              >
                <Plus />
                Importer
              </button>
              {p.media.map((x) => (
                <button
                  key={x.file}
                  className={"item " + (x === m ? "active" : "")}
                  onClick={() => {
                    select(x.file);
                    play(false);
                  }}
                >
                  {x.video ? <Film /> : <AudioLines />}
                  <div>
                    {x.name}
                    <small>
                      {x.video || "Audio"} · {time(x.duration)}
                    </small>
                  </div>
                </button>
              ))}
            </article>
            <article className="preview">
              <h3>Moniteur source</h3>
              {m ? (
                <>
                  <video
                    key={m.file}
                    controls
                    ref={player}
                    onLoadedMetadata={(e) => {
                      if (pendingSeek.current !== null) {
                        e.currentTarget.currentTime =
                          pendingSeek.current / 1000;
                        pendingSeek.current = null;
                      }
                    }}
                    src={url + "/source/" + m.file}
                    onError={() =>
                      error(
                        "Aperçu indisponible pour ce codec dans ce navigateur.",
                      )
                    }
                    onTimeUpdate={(e) => {
                      if (!playing) return;
                      const v = e.currentTarget,
                        t = v.currentTime * 1000;
                      const next = m.ranges.find(([, b]) => b > t);
                      if (!next) {
                        v.pause();
                        play(false);
                      } else if (t + 1 < next[0])
                        v.currentTime = next[0] / 1000;
                    }}
                  />
                  <section>
                    <button
                      disabled={!m.ranges.length}
                      onClick={() => {
                        const v = player.current!;
                        if (playing) v.pause();
                        else {
                          v.currentTime = m.ranges[0][0] / 1000;
                          v.play().catch((e) => error(String(e)));
                        }
                        play(!playing);
                      }}
                    >
                      {playing ? "Arrêter" : "Lire les extraits"}
                    </button>
                    <small>
                      {m.ranges.length} extrait
                      {m.ranges.length === 1 ? "" : "s"}
                    </small>
                  </section>
                </>
              ) : (
                <center>
                  <Film />
                  <p>Importe une vidéo ou un fichier audio</p>
                </center>
              )}
            </article>
            <article>
              <h3>Pré-montage</h3>
              {m ? (
                <fieldset disabled={busy}>
                  <label>
                    Seuil automatique
                    <input
                      type="checkbox"
                      checked={adaptive}
                      onChange={(e) => auto(e.target.checked)}
                    />
                  </label>
                  <label>
                    Marge (ms)
                    <input
                      type="number"
                      min="0"
                      max="1000"
                      value={margin}
                      onChange={(e) => pad(+e.target.value)}
                    />
                  </label>
                  <label>
                    Seuil silence (dB){" "}
                    <input
                      type="number"
                      disabled={adaptive}
                      min={-80}
                      max={-10}
                      value={threshold}
                      onChange={(e) => setThreshold(Number(e.target.value))}
                    />
                  </label>
                  <label>
                    Durée minimale (s){" "}
                    <input
                      type="number"
                      min={0.1}
                      max={5}
                      step={0.1}
                      value={minimum}
                      onChange={(e) => setMinimum(Number(e.target.value))}
                    />
                  </label>
                  <label>
                    Modèle Whisper{" "}
                    <select
                      value={model}
                      onChange={(e) => setModel(e.target.value)}
                    >
                      <option value="">
                        {catalog?.default || "Par défaut"}{" "}
                        {catalog?.ready ? "✓" : ""}
                      </option>
                      {[
                        "tiny",
                        "base",
                        "small",
                        "medium",
                        "large-v3",
                        "turbo",
                      ].map((x) => (
                        <option value={x} key={x}>
                          {x} {catalog?.models[x] ? "✓" : ""}
                        </option>
                      ))}
                    </select>
                  </label>
                  {catalog &&
                    !(model ? catalog.models[model] : catalog.ready) && (
                      <button
                        onClick={() => {
                          const choice = model || catalog.default;
                          if (!Object.hasOwn(catalog.models, choice)) {
                            error("Sélectionne un modèle du catalogue.");
                            return;
                          }
                          if (
                            confirm(
                              "Télécharger " +
                                choice +
                                " depuis Hugging Face ? Les grands modèles peuvent occuper plusieurs Go.",
                            )
                          )
                            perform(() =>
                              api(
                                url + "/" + m.file + "/install?model=" + choice,
                                null,
                              ),
                            );
                        }}
                      >
                        Télécharger {model || catalog.default}
                      </button>
                    )}
                  <button disabled={!m.audio} onClick={() => edit("detect")}>
                    <AudioLines />
                    Détecter les silences
                  </button>
                  {m.sounds && (
                    <small>Seuil utilisé · {m.threshold ?? "—"} dB</small>
                  )}
                  {m.sounds && (
                    <button onClick={() => edit("cut", m.sounds)}>
                      <Scissors />
                      Garder {m.sounds.length} extrait
                      {m.sounds.length === 1 ? "" : "s"}
                    </button>
                  )}
                  <button onClick={() => edit("cut", [[0, m.duration]])}>
                    <Undo2 />
                    Restaurer la durée
                  </button>
                  {m.audio && (
                    <details>
                      <summary>
                        Voix · {m.enhanced ? "traitée" : "originale"}
                      </summary>
                      <p>Écoute jusqu’à 12 secondes depuis le curseur.</p>
                      <section>
                        {["Avant", "Après"].map((label, i) => (
                          <button
                            key={i}
                            onClick={() => {
                              player.current?.pause();
                              setListen(
                                url +
                                  "/listen/" +
                                  m.file +
                                  "?start=" +
                                  Math.floor(
                                    (player.current?.currentTime || 0) * 1000,
                                  ) +
                                  "&enhanced=" +
                                  !!i,
                              );
                            }}
                          >
                            {label}
                          </button>
                        ))}
                      </section>
                      {listen.includes(m.file) && (
                        <audio
                          key={listen}
                          src={listen}
                          controls
                          autoPlay
                          onError={() => error("Extrait audio indisponible")}
                        />
                      )}
                      <button
                        onClick={() =>
                          edit(m.enhanced ? "original" : "enhance")
                        }
                      >
                        {m.enhanced
                          ? "Revenir au son original"
                          : "Nettoyer et normaliser le MP4"}
                      </button>
                    </details>
                  )}
                  <button disabled={!m.audio} onClick={() => edit("speech")}>
                    <Captions />
                    Transcrire
                  </button>
                  {!!m.words.length && (
                    <details>
                      <summary>Corriger · {m.words.length} mots</summary>
                      <p>Choisis un mot pour le retrouver et le corriger.</p>
                      <div className="words">
                        {m.words
                          .slice(wordPage, wordPage + 60)
                          .map(([x, , word], i) => (
                            <button
                              key={i}
                              title={time(x)}
                              onClick={() => {
                                if (player.current) {
                                  player.current.pause();
                                  player.current.currentTime = x / 1000;
                                }
                                const text = prompt(
                                  "Texte à " + time(x),
                                  word.trim(),
                                )?.trim();
                                if (text && text !== word.trim())
                                  perform(() =>
                                    api(url + "/words/" + m.file, {
                                      index: wordPage + i,
                                      text,
                                    }),
                                  );
                              }}
                            >
                              {word}
                            </button>
                          ))}
                      </div>
                      <section>
                        <button
                          disabled={!wordPage}
                          onClick={() => pageWords(wordPage - 60)}
                        >
                          Précédent
                        </button>
                        <button
                          disabled={wordPage + 60 >= m.words.length}
                          onClick={() => pageWords(wordPage + 60)}
                        >
                          Suivant
                        </button>
                      </section>
                    </details>
                  )}
                  {!!m.words.length && (
                    <button onClick={() => edit("analyze")}>
                      Analyser avec LM Studio
                    </button>
                  )}
                  {m.review && (
                    <details open>
                      <summary>Proposition à vérifier</summary>
                      <p>{m.review.summary}</p>
                      {m.review.keep.map((x) => (
                        <p key={x.start}>
                          {time(x.start)} → {time(x.end)} · {x.reason}
                        </p>
                      ))}
                      <button
                        onClick={() => {
                          if (
                            confirm(
                              "Remplacer les plages de cette source par la proposition ?",
                            )
                          )
                            edit(
                              "cut",
                              m.review!.keep.map((x) => [x.start, x.end]),
                            );
                        }}
                      >
                        Appliquer ces plages
                      </button>
                      <button onClick={() => edit("dismiss")}>Ignorer</button>
                    </details>
                  )}
                  <button disabled={!m.video} onClick={() => edit("scenes")}>
                    Détecter les scènes
                  </button>
                  {m.scenes?.map((t) => (
                    <button
                      key={t}
                      onClick={() => {
                        if (player.current) {
                          play(false);
                          player.current.currentTime = t / 1000;
                        }
                      }}
                    >
                      Scène · {time(t)}
                    </button>
                  ))}
                  {!!m.scenes?.length && (
                    <button onClick={() => split(m.scenes!)}>
                      Découper par scène
                    </button>
                  )}
                  <button
                    onClick={() =>
                      split([
                        Math.round((player.current?.currentTime || 0) * 1000),
                      ])
                    }
                  >
                    <Scissors />
                    Couper au curseur
                  </button>
                  <h3>Plages retenues · secondes</h3>
                  {m.ranges.map(([a, b], i) => (
                    <form
                      key={m.file + "-" + a + "-" + b}
                      onSubmit={(e) => {
                        e.preventDefault();
                        const d = new FormData(e.currentTarget);
                        edit(
                          "cut",
                          m.ranges.map((r, j) =>
                            i === j
                              ? [
                                  Math.round(Number(d.get("a")) * 1000),
                                  Math.round(Number(d.get("b")) * 1000),
                                ]
                              : r,
                          ),
                        );
                      }}
                    >
                      <input
                        aria-label="Début"
                        name="a"
                        type="number"
                        step=".001"
                        required
                        defaultValue={a / 1000}
                      />
                      <input
                        aria-label="Fin"
                        name="b"
                        type="number"
                        step=".001"
                        required
                        defaultValue={b / 1000}
                      />
                      <button>OK</button>
                      <button
                        type="button"
                        aria-label={"Retirer l’extrait " + (i + 1)}
                        onClick={() =>
                          edit(
                            "cut",
                            m.ranges.filter((_, j) => i !== j),
                          )
                        }
                      >
                        ×
                      </button>
                    </form>
                  ))}
                </fieldset>
              ) : (
                <p>Sélectionne une source.</p>
              )}
            </article>
          </main>
          <article>
            <section>
              <h3>Timeline · {time(total)}</h3>
              <button
                disabled={busy || !m || !p.history?.length}
                onClick={() => edit("undo")}
              >
                <Undo2 /> Annuler
              </button>
              <button
                disabled={busy || !m || !p.redo?.length}
                onClick={() => edit("redo")}
              >
                Rétablir
              </button>
              <div className="space" />
              {m && (
                <>
                  <button disabled={busy} onClick={() => edit("left")}>
                    <ArrowLeft />
                    Avancer
                  </button>
                  <button disabled={busy} onClick={() => edit("right")}>
                    Reculer
                    <ArrowRight />
                  </button>
                </>
              )}
            </section>
            <div className="scroll">
              {(["video", "audio"] as const).map((k) => (
                <div key={k} className={"track " + k}>
                  {k === "video" ? "V1" : "A1"}
                  {p.media.flatMap((x) =>
                    x.ranges.map(([a, b]) => (
                      <button
                        key={x.file + a}
                        title={x.name + " · " + time(b - a)}
                        style={{ flexGrow: b - a, opacity: x[k] ? 1 : 0.18 }}
                        className={x === m ? "chosen" : ""}
                        onClick={() => {
                          select(x.file);
                          play(false);
                          const v = player.current;
                          if (v) {
                            v.pause();
                            if (m === x) v.currentTime = a / 1000;
                            else pendingSeek.current = a;
                          }
                        }}
                      >
                        {x.name}
                      </button>
                    )),
                  )}
                </div>
              ))}
            </div>
          </article>
        </>
      )}
      <footer
        role="status"
        className={err || p?.status.startsWith("Erreur") ? "error" : ""}
      >
        {err || loading || p?.status}
        {p?.busy && (
          <>
            <progress />
            <button
              onClick={() =>
                perform(() => api(url + "/cancel", null), "Arrêt demandé…")
              }
            >
              Arrêter la tâche
            </button>
          </>
        )}
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<Studio />);
