import type { RequirementItem } from "@epc/ui";

/** What a deliverable (documental) requirement asks for. */
export const DELIVERABLES = ["analysis", "drawings", "calculation", "specification", "report", "other"] as const;

/** A filter by the kind of requirement: its type, and for a deliverable what it asks for. Empty: no filter. */
export interface Filter { type: string; deliverable: string }

/** The dictionary key of a type of requirement (the types have a space or an accent in their names). */
export const typeKey = (type: string): string => "u.r.type." + type.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/\s+/g, "");

const matches = (r: RequirementItem, f: Filter) => (!f.type || r.type === f.type) && (!f.deliverable || (r.deliverable ?? "") === f.deliverable);

/** The requirements of a discipline ("" is all of them) and a kind. */
export const byFilter = (all: RequirementItem[], discipline: string, f: Filter): RequirementItem[] => all.filter((r) => (!discipline || r.discipline === discipline) && matches(r, f));

export const countBy = (all: RequirementItem[], discipline: string, f: Filter): number => byFilter(all, discipline, f).length;
