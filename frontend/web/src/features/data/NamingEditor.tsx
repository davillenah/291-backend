import { useRef } from "react";
import { Badge, Key, NamingConfig, useI18n } from "@epc/ui";
import { DEFAULTS, DISCIPLINES, FIELDS, TYPES, example, templateError } from "./naming";

/** The naming of documents of a client: the template (fields between braces, added with a click), the codes of its disciplines and kinds of document, and a sample name that follows what is written.
 *  `value` is null while the client uses the platform's standard. */
export default function NamingEditor({ value, onChange, errors }: { value: NamingConfig | null; onChange: (v: NamingConfig | null) => void; errors: Record<string, string> }) {
  const { t } = useI18n();
  const input = useRef<HTMLInputElement>(null);
  const cfg = value ?? DEFAULTS;
  const set = (patch: Partial<NamingConfig>) => onChange({ ...cfg, ...patch });
  const insert = (field: string) => {                          // at the cursor, so that the template is built by clicking
    const el = input.current;
    const at = el?.selectionStart ?? cfg.template.length;
    const end = el?.selectionEnd ?? at;
    set({ template: cfg.template.slice(0, at) + `{${field}}` + cfg.template.slice(end) });
  };
  const wrong = templateError(cfg.template);
  return (
    <div className="card" style={{ marginTop: 12 }}>
      <div className="row between">
        <h3 style={{ margin: 0 }}>{t("naming.title")} <Badge tone={value ? "accent" : undefined}>{value ? t("naming.custom") : t("naming.standard")}</Badge></h3>
        {value && <button type="button" onClick={() => onChange(null)}>{t("naming.useStandard")}</button>}
      </div>
      <p className="muted small">{t("naming.help")}</p>
      <label className="field"><span>{t("naming.template")}</span>
        <input ref={input} className="mono" value={cfg.template} onChange={(e) => set({ template: e.target.value })} aria-label={t("naming.template")} />
        {(errors["naming.template"] || wrong) && <small className="err">{errors["naming.template"] ?? wrong}</small>}
      </label>
      <div className="row" style={{ flexWrap: "wrap", margin: "6px 0" }} role="group" aria-label={t("naming.insert")}>
        <span className="muted small">{t("naming.insert")}:</span>
        {FIELDS.map((f) => <button key={f} type="button" className="chipbtn" onClick={() => insert(f)} title={`{${f}}`}>{t(("naming.f." + f) as Key)}</button>)}
      </div>
      <p style={{ margin: "6px 0" }}>{t("naming.example")}: <b className="mono" aria-label={t("naming.example")}>{wrong ? "—" : example(cfg)}</b></p>
      <div className="cols2">
        <div>
          <div className="muted small">{t("naming.disciplines")}</div>
          {DISCIPLINES.map((d) => (
            <label key={d} className="row" style={{ marginBottom: 4 }}>
              <span style={{ width: 150 }}>{t(("projects.disc." + d) as Key)}</span>
              <input className="mono" style={{ width: 80 }} value={cfg.disciplines[d] ?? ""} onChange={(e) => set({ disciplines: { ...cfg.disciplines, [d]: e.target.value.toUpperCase() } })} aria-label={t(("projects.disc." + d) as Key)} />
            </label>
          ))}
          {errors["naming.disciplines"] && <small className="err">{errors["naming.disciplines"]}</small>}
        </div>
        <div>
          <div className="muted small">{t("naming.types")}</div>
          {TYPES.map((k) => (
            <label key={k} className="row" style={{ marginBottom: 4 }}>
              <span style={{ width: 170 }}>{t(("naming.type." + k) as Key)}</span>
              <input className="mono" style={{ width: 80 }} value={cfg.types[k] ?? ""} onChange={(e) => set({ types: { ...cfg.types, [k]: e.target.value.toUpperCase() } })} aria-label={t(("naming.type." + k) as Key)} />
            </label>
          ))}
          {errors["naming.types"] && <small className="err">{errors["naming.types"]}</small>}
          <label className="row" style={{ marginTop: 8 }}>
            <span style={{ width: 170 }}>{t("naming.digits")}</span>
            <input type="number" min={1} max={6} style={{ width: 80 }} value={cfg.number_digits} onChange={(e) => set({ number_digits: Number(e.target.value) || 3 })} aria-label={t("naming.digits")} />
          </label>
          {errors["naming.number_digits"] && <small className="err">{errors["naming.number_digits"]}</small>}
        </div>
      </div>
    </div>
  );
}
