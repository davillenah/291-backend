import { useI18n } from "@epc/ui";
import { parseCsv, toCsv } from "./csvTable";

/** A CSV document as a table to fill in (the first row is the header): the text stays the one git follows. */
export default function CsvGrid({ text, readOnly, onChange }: { text: string; readOnly: boolean; onChange: (text: string) => void }) {
  const { t } = useI18n();
  const rows = parseCsv(text);
  const [head = [], ...body] = rows;
  const set = (r: number, c: number, v: string) => onChange(toCsv(rows.map((row, i) => (i === r + 1 ? row.map((x, j) => (j === c ? v : x)) : row))));
  const add = () => onChange(toCsv([...rows, head.map(() => "")]));
  const drop = (r: number) => onChange(toCsv(rows.filter((_, i) => i !== r + 1)));
  if (head.length === 0) return <div className="state">{t("eng.documents.noColumns")}</div>;
  return (
    <div className="scroll">
      <table className="csvgrid">
        <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}<th /></tr></thead>
        <tbody>
          {body.map((row, r) => (
            <tr key={r}>
              {head.map((h, c) => <td key={h}><input value={row[c] ?? ""} readOnly={readOnly} aria-label={`${h} ${r + 1}`} onChange={(e) => set(r, c, e.target.value)} /></td>)}
              <td>{!readOnly && <button aria-label={`${t("eng.documents.delRow")} ${r + 1}`} title={t("eng.documents.delRow")} onClick={() => drop(r)}>×</button>}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {!readOnly && <button onClick={add}>{t("eng.documents.addRow")}</button>}
    </div>
  );
}
