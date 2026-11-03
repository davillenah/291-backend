import type { NamingConfig } from "@epc/ui";

/** The naming of documents a client asks for. Mirrors the server (`masterdata/naming.py`): the template, its fields, and a sample name so that the person sees what it gives before saving. */
export const FIELDS = ["task", "area", "so", "disc", "type", "number", "description", "project", "client"] as const;
export const PROJECT_FIELDS = ["task", "area", "so"] as const;
export const DISCIPLINES = ["architecture", "civil", "mechanical", "electrical", "instrumentation", "hvac", "fire", "telecom"] as const;
export const TYPES = ["memo", "summary", "lighting", "receptacles", "sld", "mld", "layout", "other"] as const;
export const DEFAULT_TEMPLATE = "{task}-{area}-{so}-{disc}-{type}-{number}_{description}";
export const DEFAULTS: NamingConfig = {
  template: DEFAULT_TEMPLATE,
  disciplines: { architecture: "A", civil: "C", mechanical: "M", electrical: "E", instrumentation: "I", hvac: "H", fire: "F", telecom: "T" },
  types: { memo: "MC", summary: "SP", lighting: "ILU", receptacles: "TOM", sld: "SLD", mld: "MLD", layout: "PLN", other: "DOC" },
  number_digits: 3,
};

/** A description as it goes in a file name: no accents, capitals, `_` between words. */
export const clean = (text: string): string => text.normalize("NFKD").replace(/[̀-ͯ]/g, "").toUpperCase().replace(/[^A-Z0-9]+/g, "_").replace(/^_+|_+$/g, "");

export const tokensOf = (template: string): string[] => [...template.matchAll(/\{(\w+)\}/g)].map((m) => m[1]);

/** What is wrong with a template, in words (null when it is fine): the server says the same when it is saved. */
export function templateError(template: string): string | null {
  const unknown = [...new Set(tokensOf(template))].filter((x) => !(FIELDS as readonly string[]).includes(x));
  if (unknown.length) return "unknown: " + unknown.map((u) => `{${u}}`).join(", ");
  if (tokensOf(template).filter((x) => x === "number").length !== 1) return "{number}";
  if (/[\/:*?"<>|\s]/.test(template.replace(/\{\w+\}/g, ""))) return "file name";
  return null;
}

/** A sample name by a naming (the one the server shows for the example project). */
export function example(cfg: NamingConfig, values: Record<string, string> = { task: "2015", area: "111", so: "SO657523" }): string {
  const v: Record<string, string> = {
    task: clean(values.task ?? ""), area: clean(values.area ?? ""), so: clean(values.so ?? ""), disc: cfg.disciplines.electrical || "E", type: cfg.types.sld || cfg.types.other,
    number: String(1).padStart(cfg.number_digits, "0"), description: clean("Conexiones de luminarias"), project: "P_1", client: "FORD",
  };
  const name = cfg.template.replace(/\{(\w+)\}/g, (_, k: string) => v[k] ?? "");
  return name.replace(/[-_]{2,}/g, (m) => m[0]).replace(/^[-_]+|[-_]+$/g, "");
}
