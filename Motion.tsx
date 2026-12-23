import { Player } from "@remotion/player";
import { AbsoluteFill, Html5Video, useCurrentFrame } from "remotion";
import { useState, useEffect } from "react";

type Style = { title: string; captions: boolean; transitions: boolean };
type Data = {
  duration: number;
  cuts: number[];
  words: [number, number, string][];
};
type Props = Data & Style & { src: string };
function Composition({
  src,
  title,
  captions,
  transitions,
  cuts,
  words,
}: Props) {
  const t = useCurrentFrame() * 40;
  const word = words.find(([a, b]) => a <= t && t < b);
  const fade = transitions
    ? cuts.reduce((max, x) => Math.max(max, 1 - Math.abs(t - x) / 120), 0)
    : 0;
  return (
    <AbsoluteFill
      style={{
        background: "black",
        color: "white",
        fontFamily: "Arial",
        fontWeight: 700,
        textAlign: "center",
        textShadow: "0 2px 6px black",
      }}
    >
      <Html5Video
        src={src}
        style={{
          width: "100%",
          height: "100%",
          margin: 0,
          objectFit: "contain",
        }}
      />
      <AbsoluteFill style={{ background: "black", opacity: fade }} />
      {t < 3000 && (
        <AbsoluteFill
          style={{
            justifyContent: "center",
            fontSize: 76,
            opacity: Math.min(1, t / 250, (3000 - t) / 300),
            transform: "translateY(" + (30 - Math.min(1, t / 400) * 50) + "px)",
          }}
        >
          {title}
        </AbsoluteFill>
      )}
      {captions && word && (
        <div
          style={{
            position: "absolute",
            bottom: 72,
            width: "100%",
            fontSize: 62,
            color: "#c0d3ff",
          }}
        >
          {word[2]}
        </div>
      )}
    </AbsoluteFill>
  );
}
export default function Motion({
  url,
  version,
  style,
  close,
  submit,
}: {
  url: string;
  version: string;
  style?: Style;
  close: () => void;
  submit: (v: Style) => void;
}) {
  const [opts, set] = useState(
    style || { title: "", captions: true, transitions: true },
  );
  const [data, load] = useState<Data>();
  const [error, fail] = useState("");
  useEffect(() => {
    fetch(url + "/events")
      .then((r) => {
        if (!r.ok) throw Error("Montage indisponible");
        return r.json();
      })
      .then(load)
      .catch((e) => fail(String(e)));
  }, [url]);
  return (
    <dialog
      ref={(d) => {
        if (d && !d.open) d.showModal();
      }}
      onCancel={close}
    >
      <section>
        <h3>Habillage · Remotion</h3>
        <div className="space" />
        <button onClick={close}>Fermer</button>
      </section>
      {error}
      {data && (
        <Player
          component={Composition}
          inputProps={{ ...data, ...opts, src: url + "/movie/" + version }}
          compositionWidth={1280}
          compositionHeight={720}
          durationInFrames={Math.max(1, Math.round(data.duration / 40))}
          fps={25}
          controls
          style={{ width: "100%", maxHeight: "56vh", margin: "16px auto" }}
        />
      )}
      <section>
        <input
          placeholder="Titre animé"
          maxLength={60}
          value={opts.title}
          onChange={(e) => set({ ...opts, title: e.target.value })}
        />
        <label>
          <input
            type="checkbox"
            checked={opts.transitions}
            onChange={(e) => set({ ...opts, transitions: e.target.checked })}
          />
          Fondus
        </label>
        <label>
          <input
            type="checkbox"
            checked={opts.captions}
            onChange={(e) => set({ ...opts, captions: e.target.checked })}
          />
          Mots animés
        </label>
        <button
          className="accent"
          disabled={!data}
          onClick={() => submit(opts)}
        >
          Rendre avec effets
        </button>
      </section>
      <p>
        Aperçu indicatif. Le rendu FFmpeg conserve le MP4 initial. Les mots
        animés nécessitent une transcription.
      </p>
    </dialog>
  );
}
