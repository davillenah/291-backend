import { describe, expect, it } from "vitest";
import { parseCsv, toCsv } from "./csvTable";

describe("the CSV of an engineering table", () => {
  it("reads and writes cells with the separator, quotes and a decimal comma", () => {
    const rows = [["tag", "description", "load"], ["M-01", 'Bomba "A"; principal', "2,5"]];
    expect(parseCsv(toCsv(rows))).toEqual(rows);
    expect(toCsv(rows)).toContain('"Bomba ""A""; principal"');
  });

  it("reads a table with commas when the header uses them", () => {
    expect(parseCsv("tag,load\nA,2\n")).toEqual([["tag", "load"], ["A", "2"]]);
  });

  it("keeps a row that was added empty and drops the blank lines", () => {
    expect(parseCsv("a;b\n\n;\n")).toEqual([["a", "b"], ["", ""]]);
  });
});
