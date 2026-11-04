import { ReactNode } from "react";
import { Key, useI18n } from "@epc/ui";
import { Anchor, FIELD_KEYS, Group, hasMarkup, Pen, PENS, SheetConfig, SheetElement, textMarkup, textPlain, withTextHeights } from "./sheetModel";

/** A measure in mm: typed, or stepped by the arrows; a half-typed value is not sent. */
export function Mm({ label, value, onChange, step = 0.1, min, max }: { label: string; value: number | undefined; onChange: (v: number) => void; step?: number; min?: number; max?: number }) {
  return (
    <label className="field sheet-mm"><span>{label}</span>
      <input type="number" step={step} min={min} max={max} value={value == null ? "" : Math.round(value * 100) / 100} aria-label={label}
        onChange={(e) => { const v = parseFloat(e.target.value); if (Number.isFinite(v)) onChange(v); }} />
    </label>
  );
}

const group = (id: string, title: string, body: ReactNode) => <fieldset key={id} className="sheet-group"><legend>{title}</legend>{body}</fieldset>;

/** The properties of the selected element of the title block: where it is, how thick or how tall, what it says. */
export function ElementInspector({ el, pens, onChange, onRole, onDelete, onDuplicate }: {
  el: SheetElement; pens: Record<Pen, number>; onChange: (patch: Partial<SheetElement>) => void; onRole: (role: Pen | null) => void; onDelete: () => void; onDuplicate: () => void;
}) {
  const { t } = useI18n();
  const tl = (k: string) => t(("sheets." + k) as Key);
  const own = el.kind === "line" ? el.w : el.lw;
  const stroke = el.kind === "line" || el.kind === "rect" ? group("stroke", tl("el.stroke"), (
    <>
      <label className="field"><span>{tl("el.pen")}</span>
        <select value={own != null ? "own" : el.pen ?? ""} aria-label={tl("el.pen")} onChange={(e) => (e.target.value === "own" ? onChange(el.kind === "line" ? { w: pens[el.pen ?? "cell"] } : { lw: pens[el.pen ?? "outline"] }) : onRole((e.target.value || null) as Pen | null))}>
          {PENS.map((p) => <option key={p} value={p}>{tl("pen." + p)} ({pens[p]} mm)</option>)}
          <option value="own">{tl("el.ownWidth")}</option>
        </select>
      </label>
      {own != null && <Mm label={tl("el.width")} value={own} step={0.05} min={0.05} max={3} onChange={(v) => onChange(el.kind === "line" ? { w: v } : { lw: v })} />}
    </>
  )) : null;
  return (
    <div className="sheet-inspector" role="group" aria-label={tl("el.title")}>
      <div className="row between"><b>{tl("kind." + el.kind)}</b><span className="muted small mono">{el.id}</span></div>
      {el.kind === "line" && group("pos", tl("el.position"), <div className="cols2"><Mm label="x1" value={el.x1} onChange={(v) => onChange({ x1: v })} /><Mm label="y1" value={el.y1} onChange={(v) => onChange({ y1: v })} /><Mm label="x2" value={el.x2} onChange={(v) => onChange({ x2: v })} /><Mm label="y2" value={el.y2} onChange={(v) => onChange({ y2: v })} /></div>)}
      {(el.kind === "rect" || el.kind === "logo") && group("pos", tl("el.position"), <div className="cols2"><Mm label="x" value={el.x} onChange={(v) => onChange({ x: v })} /><Mm label="y" value={el.y} onChange={(v) => onChange({ y: v })} /><Mm label={tl("el.w")} value={el.w} min={0.5} onChange={(v) => onChange({ w: v })} /><Mm label={tl("el.h")} value={el.h} min={0.5} onChange={(v) => onChange({ h: v })} /></div>)}
      {el.kind === "text" && (
        <>
          {group("pos", tl("el.position"), <div className="cols2"><Mm label="x" value={el.x} onChange={(v) => onChange({ x: v })} /><Mm label="y" value={el.y} onChange={(v) => onChange({ y: v })} /></div>)}
          {group("text", tl("el.text"), (
            <>
              <label className="field"><span>{tl("el.content")}</span>
                <input value={textPlain(el.text ?? "")} disabled={hasMarkup(el.text ?? "")} title={hasMarkup(el.text ?? "") ? tl("el.markup") : undefined} aria-label={tl("el.content")} maxLength={200} onChange={(e) => onChange({ text: textMarkup(e.target.value) })} /></label>
              <Mm label={tl("el.height")} value={el.h} step={0.1} min={0.5} max={20} onChange={(v) => onChange({ h: v })} />
              <div className="cols2">
                <label className="field"><span>{tl("el.anchor")}</span>
                  <select value={el.anchor ?? "start"} aria-label={tl("el.anchor")} onChange={(e) => onChange({ anchor: e.target.value as Anchor })}>{(["start", "middle", "end"] as Anchor[]).map((a) => <option key={a} value={a}>{tl("anchor." + a)}</option>)}</select></label>
                <label className="field"><span>{tl("el.group")}</span>
                  <select value={el.group ?? "var"} aria-label={tl("el.group")} onChange={(e) => onChange({ group: e.target.value as Group })}>{(["txt", "var", "rojo"] as Group[]).map((g) => <option key={g} value={g}>{tl("group." + g)}</option>)}</select></label>
              </div>
              <label className="field"><span>{tl("el.field")}</span>
                <select value={el.key ?? ""} aria-label={tl("el.field")} onChange={(e) => onChange({ key: e.target.value, ...(e.target.value ? { text: `{${e.target.value}}` } : {}) })}>
                  <option value="">{tl("el.noField")}</option>{FIELD_KEYS.map((k) => <option key={k} value={k}>{k}</option>)}</select></label>
              <label className="row"><input type="checkbox" checked={!!el.bold} onChange={(e) => onChange({ bold: e.target.checked })} /> {tl("el.bold")}</label>
            </>
          ))}
        </>
      )}
      {el.kind === "symbol" && group("pos", tl("el.position"), <div className="cols2"><Mm label="dx" value={el.dx ?? 0} onChange={(v) => onChange({ dx: v })} /><Mm label="dy" value={el.dy ?? 0} onChange={(v) => onChange({ dy: v })} /></div>)}
      {el.kind === "logo" && group("logo", tl("el.logo"), (
        <>
          <label className="field"><span>{tl("el.label")}</span><input value={el.label ?? ""} aria-label={tl("el.label")} maxLength={40} onChange={(e) => onChange({ label: e.target.value })} /></label>
          <p className="muted small">{tl("el.logoHelp")}</p>
        </>
      ))}
      {stroke}
      <div className="row" style={{ gap: 6 }}>
        <button type="button" onClick={onDuplicate} disabled={el.kind === "logo"}>{tl("duplicate")}</button>
        <button type="button" onClick={onDelete} disabled={el.kind === "logo"}>{tl("delete")}</button>
      </div>
    </div>
  );
}

/** The measures of the whole sheet: margins, strip, pens, text heights and the box of the title block. */
export function GeneralInspector({ config, onChange }: { config: SheetConfig; onChange: (c: SheetConfig) => void }) {
  const { t } = useI18n();
  const tl = (k: string) => t(("sheets." + k) as Key);
  const set = <K extends "frame" | "pens" | "text" | "block">(part: K, patch: Partial<SheetConfig[K]>) => onChange({ ...config, [part]: { ...config[part], ...patch } });
  return (
    <div className="sheet-inspector">
      {group("frame", tl("frame"), <div className="cols2"><Mm label={tl("frame.left")} value={config.frame.margin_left} step={1} min={0} max={60} onChange={(v) => set("frame", { margin_left: v })} /><Mm label={tl("frame.other")} value={config.frame.margin} step={1} min={0} max={60} onChange={(v) => set("frame", { margin: v })} /><Mm label={tl("frame.strip")} value={config.frame.strip} step={1} min={0} max={12} onChange={(v) => set("frame", { strip: v })} /></div>)}
      {group("pens", tl("pens"), <div className="cols2">{PENS.map((p) => <Mm key={p} label={tl("pen." + p)} value={config.pens[p]} step={0.05} min={0.05} max={3} onChange={(v) => set("pens", { [p]: v } as Partial<Record<Pen, number>>)} />)}</div>)}
      {group("text", tl("textHeights"), (
        <>
          <Mm label={tl("text.coordinates")} value={config.text.coordinates} min={1} max={12} onChange={(v) => set("text", { coordinates: v })} />
          <Mm label={tl("text.block")} value={config.text.block} min={0.8} max={10} onChange={(v) => set("text", { block: v })} />
          <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
            <button type="button" onClick={() => onChange(withTextHeights(config, "txt", config.text.block))}>{tl("applyLabels")}</button>
            <button type="button" onClick={() => onChange(withTextHeights(config, "var", config.text.block))}>{tl("applyValues")}</button>
          </div>
        </>
      ))}
      {group("block", tl("blockBox"), <div className="cols2"><Mm label={tl("block.width")} value={config.block.width} step={1} min={60} max={400} onChange={(v) => set("block", { width: v })} /><Mm label={tl("block.height")} value={config.block.height} step={1} min={20} max={160} onChange={(v) => set("block", { height: v })} /><Mm label={tl("block.mods")} value={config.block.modifications_height} step={0.5} min={5} max={100} onChange={(v) => set("block", { modifications_height: v })} /></div>)}
    </div>
  );
}
