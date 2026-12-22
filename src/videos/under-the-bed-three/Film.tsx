import React, { useLayoutEffect, useMemo, useRef, useState } from "react";
import { AbsoluteFill, cancelRender, continueRender, delayRender, getInputProps, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Montserrat";
import words from "../../../public/under-the-bed/words.json";
import { PovRenderer } from "./engine";
import { SHOTS } from "./shots";
import { DUR, FPS, type ShotName } from "./parts";

const { fontFamily } = loadFont("normal", { weights: ["500", "800"], subsets: ["latin"] });
const T0 = {} as Record<ShotName, number>; let acc = 0; for (const k of Object.keys(DUR) as ShotName[]) { T0[k] = acc; acc = Math.round((acc + DUR[k]) * 1000) / 1000; }
export const END = acc; export const FRAMES = Math.round((END + 1) * FPS);
const cuts = (Object.keys(DUR) as ShotName[]).map((k) => ({ k, a: Math.round(T0[k] * FPS), b: Math.round((T0[k] + DUR[k]) * FPS) }));
export const at = (f: number) => cuts.find((c) => f >= c.a && f < c.b);

/** draws one film frame; q = pictures per frame, px = share of 1080x1920, lab = "<shot>" shows only that shot */
export const Picture: React.FC = () => {
  const p = getInputProps() as { q?: number; px?: number; prof?: number; ss?: number }; const q = p.q ?? 32, px = p.px ?? 0.5; const f = useCurrentFrame(), { width, height } = useVideoConfig(); const c = useRef<HTMLCanvasElement>(null), R = useRef<PovRenderer | null>(null), cur = useRef<string>(""); const cut = at(f); const w = Math.round((width * px) / 2) * 2, h = Math.round((height * px) / 2) * 2;
  useLayoutEffect(() => {
    if (!cut) return; const id = delayRender(`frame ${f}`, { timeoutInMilliseconds: 1500000 }); let dead = false;
    (async () => { const r = (R.current ??= new PovRenderer(c.current!, w, h, q, px > 0.75 ? 1536 : px > 0.4 ? 1280 : 768, p.ss ?? 0.5)); const t0 = performance.now(); if (cur.current !== cut.k) { const s = await SHOTS[cut.k](); r.setShot(s); cur.current = cut.k; if (p.prof) { r.render((f - cut.a) / FPS, f, FPS); r.profile = true; } } const load = Math.round(performance.now() - t0); if (dead) return; r.render((f - cut.a) / FPS, f, FPS); if (p.prof === 2) console.log("FRAME bench " + JSON.stringify(r.bench((f - cut.a) / FPS))); console.log(`FRAME ${f} ${cut.k} ${(f - cut.a) / FPS}s load ${load} ms ${JSON.stringify(r.stats)}`); requestAnimationFrame(() => continueRender(id)); })().catch((e) => { console.log("ERROR " + (e as Error).stack); cancelRender(e); });
    return () => { dead = true; continueRender(id); };
  }, [f]);
  return <AbsoluteFill style={{ background: "#000" }}><canvas ref={c} style={{ width: "100%", height: "100%", display: cut ? "block" : "none" }} /></AbsoluteFill>;
};

type W = { word: string; start: number; end: number };
const groups = (() => { const ws = words as W[], out: W[][] = []; let cur: W[] = []; ws.forEach((w, i) => { cur.push(w); const n = ws[i + 1], s = cur.map((x) => x.word).join(" "); if (!n || /[.,:!?]$/.test(w.word) || n.start - w.end > 0.28 || cur.length >= 3 || (s + n.word).length > 17) { out.push(cur); cur = []; } }); return out; })();
export const Text: React.FC = () => {
  const t = useCurrentFrame() / FPS; const i = groups.findIndex((g, k) => t >= g[0].start - 0.04 && t < Math.min(g[g.length - 1].end + 0.22, groups[k + 1] ? groups[k + 1][0].start - 0.04 : 1e9)); const g = groups[i]; const pop = g ? Math.min(1, Math.max(0, (t - g[0].start + 0.04) / 0.07)) : 1; const label = Math.min(1, Math.max(0, (3.3 - t) / 0.3)); const [ok] = useState(true); useMemo(() => ok, [ok]);
  return (
    <AbsoluteFill style={{ fontFamily, color: "#f8f6f4", textAlign: "center" }}>
      {label > 0 && <div style={{ position: "absolute", top: 210, width: "100%", fontSize: 34, fontWeight: 500, opacity: 0.82 * label, textShadow: "0 1px 6px rgba(0,0,0,.8)" }}>Inspired by a story on r/AskReddit</div>}
      {g && <div style={{ position: "absolute", bottom: 560, width: "100%", fontSize: 78, fontWeight: 800, lineHeight: 1.1, transform: `scale(${0.94 + 0.06 * pop})`, WebkitTextStroke: "9px #101010", paintOrder: "stroke fill", textShadow: "0 4px 14px rgba(0,0,0,.55)" }}>{g.map((x) => x.word).join(" ").replace(/[.,:]$/, "")}</div>}
    </AbsoluteFill>
  );
};
export const Film: React.FC = () => <AbsoluteFill style={{ background: "#000" }}><Picture /><Text /></AbsoluteFill>;
