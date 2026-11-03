import { describe, expect, it } from "vitest";
import { DEFAULTS, clean, example, templateError, tokensOf } from "./naming";

describe("document naming of a client", () => {
  it("gives the example the client asked for", () => {
    expect(example(DEFAULTS)).toBe("2015-111-SO657523-E-SLD-001_CONEXIONES_DE_LUMINARIAS");
  });

  it("follows the template, the codes and the digits it is given", () => {
    const cfg = { ...DEFAULTS, template: "{task}-{disc}{number}", disciplines: { ...DEFAULTS.disciplines, electrical: "ELE" }, number_digits: 2 };
    expect(example(cfg)).toBe("2015-ELE01");
  });

  it("leaves no separator behind a field that is empty", () => {
    expect(example(DEFAULTS, { task: "2015", area: "", so: "" })).toBe("2015-E-SLD-001_CONEXIONES_DE_LUMINARIAS");
  });

  it("cleans a description like the server", () => {
    expect(clean("Ñandú / Cañería (segundo nivel)")).toBe("NANDU_CANERIA_SEGUNDO_NIVEL");
  });

  it("says what is wrong with a template", () => {
    expect(templateError("{task}-{disc}-{number}")).toBeNull();
    expect(templateError("{task}-{nope}-{number}")).toContain("{nope}");
    expect(templateError("{task}-{disc}")).toBe("{number}");
    expect(templateError("{task} {number}")).toBe("file name");
    expect(tokensOf("{a}-{b}_{a}")).toEqual(["a", "b", "a"]);
  });
});
