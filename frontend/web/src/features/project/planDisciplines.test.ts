import { describe, expect, it } from "vitest";
import { profileFits, projectDisciplineOf } from "./planDisciplines";

const ARQ = { id: "arquitectura" }, ELEC = { id: "electrica_BT", project_discipline: "electrical" };
const CIVIL = { id: "civil", project_discipline: "civil" }, SAN = { id: "sanitaria_cloacas", project_discipline: "civil" };

describe("plan disciplines under the discipline of the project", () => {
  it("architecture belongs to the project's Architecture", () => {
    expect(projectDisciplineOf(ARQ)).toBe("architecture");
    expect(projectDisciplineOf(ELEC)).toBe("electrical");
  });

  it("shows only the profiles of the discipline chosen when the project has several", () => {
    const all = ["architecture", "electrical", "civil"];
    expect([ARQ, ELEC, CIVIL, SAN].filter((p) => profileFits(p, "electrical", all)).map((p) => p.id)).toEqual(["electrica_BT"]);
    expect([ARQ, ELEC, CIVIL, SAN].filter((p) => profileFits(p, "civil", all)).map((p) => p.id)).toEqual(["civil", "sanitaria_cloacas"]);
    expect([ARQ, ELEC, CIVIL, SAN].filter((p) => profileFits(p, "architecture", all)).map((p) => p.id)).toEqual(["arquitectura"]);
  });

  it("keeps the architecture drawing under each discipline of a project that has no Architecture", () => {
    expect([ARQ, ELEC, CIVIL].filter((p) => profileFits(p, "electrical", ["electrical", "civil"])).map((p) => p.id)).toEqual(["arquitectura", "electrica_BT"]);
  });

  it("shows everything when the project has one discipline or none is chosen", () => {
    expect(profileFits(CIVIL, "electrical", ["electrical"])).toBe(true);
    expect(profileFits(CIVIL, undefined, ["electrical", "civil"])).toBe(true);
  });
});
