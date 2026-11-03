import { describe, expect, it } from "vitest";
import type { RequirementItem } from "@epc/ui";
import { byFilter, countBy, typeKey } from "./requirementFilters";

const R = (id: string, type: string, discipline: string, deliverable = ""): RequirementItem => ({ id, statement: id, type, priority: "media", discipline, acceptance: [], open_questions: [], source_titles: [], status: "definido", deliverable });
const ALL = [R("1", "funcional", "electrical"), R("2", "documental", "electrical", "calculation"), R("3", "documental", "architecture", "drawings"), R("4", "restricción", "general")];

describe("requirement filters", () => {
  it("filters by discipline and by kind", () => {
    expect(byFilter(ALL, "electrical", { type: "", deliverable: "" }).map((r) => r.id)).toEqual(["1", "2"]);
    expect(byFilter(ALL, "", { type: "documental", deliverable: "" }).map((r) => r.id)).toEqual(["2", "3"]);
    expect(byFilter(ALL, "", { type: "documental", deliverable: "drawings" }).map((r) => r.id)).toEqual(["3"]);
    expect(byFilter(ALL, "architecture", { type: "documental", deliverable: "calculation" })).toEqual([]);
  });

  it("counts what each button of the lists would show", () => {
    expect(countBy(ALL, "", { type: "", deliverable: "" })).toBe(4);
    expect(countBy(ALL, "electrical", { type: "documental", deliverable: "" })).toBe(1);
  });

  it("gives the key of a type whose name has a space or an accent", () => {
    expect(typeKey("no funcional")).toBe("u.r.type.nofuncional");
    expect(typeKey("restricción")).toBe("u.r.type.restriccion");
    expect(typeKey("documental")).toBe("u.r.type.documental");
  });
});
