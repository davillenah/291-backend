/** The tables of the engineering documents are CSV with `;` (what git follows): a table of cells and back. */
export const SEP = ";";

/** The cells of a CSV text; quoted cells may hold the separator, quotes (doubled) and line breaks. The separator is `;` or `,`, whichever the header uses most. */
export function parseCsv(text: string): string[][] {
  const head = text.split("\n", 1)[0];
  const sep = head.split(",").length > head.split(";").length ? "," : SEP;
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"') quoted = true;
    else if (c === sep) { row.push(cell); cell = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(cell); cell = "";
      rows.push(row); row = [];
    } else cell += c;
  }
  if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
  return rows.filter((r) => r.length > 1 || r[0].trim() !== "");          // a line with no separator and nothing in it is not a row
}

const quote = (x: string) => (/[;"\n\r]/.test(x) ? `"${x.replace(/"/g, '""')}"` : x);

export function toCsv(rows: string[][]): string {
  return rows.map((r) => r.map(quote).join(SEP)).join("\n") + (rows.length ? "\n" : "");
}
