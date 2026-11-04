import { ArchRoom } from "./planTools";

type T = (key: never | string) => string;

/** The figure of a room: the one the designer wrote in its tag when there is one (the plan's own), else the one measured from its walls. */
export const areaOf = (r: ArchRoom): number | null => r.written_m2 ?? r.area_m2;

const fmt = (v: number | null) => (v == null ? "–" : v.toLocaleString("es-AR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));

/** The areas of the rooms of the plan, in a table: the rooms are not painted on the drawing, so that the plan looks as the person drew it. */
export default function AreasPanel({ rooms, tl }: { rooms: ArchRoom[]; tl: T }) {
  if (!rooms.length) return <div className="state">{tl("plan.areas.none" as never)}</div>;
  const total = rooms.reduce((sum, r) => sum + (areaOf(r) ?? 0), 0);
  return (
    <div className="small">
      <table className="table" aria-label={tl("plan.areas.title" as never)}>
        <thead><tr><th>{tl("plan.areas.code" as never)}</th><th>{tl("plan.areas.name" as never)}</th><th style={{ textAlign: "right" }}>{tl("plan.areas.area" as never)}</th></tr></thead>
        <tbody>
          {rooms.map((r, i) => (
            <tr key={r.id}>
              <td className="mono">{r.code || `A${i + 1}`}</td>
              <td>{r.name || <span className="muted">–</span>}</td>
              <td style={{ textAlign: "right" }} title={r.written_m2 == null ? tl("plan.areas.measured" as never) : tl("plan.areas.written" as never)}>{fmt(areaOf(r))}{r.written_m2 == null && r.area_m2 != null ? " ≈" : ""}</td>
            </tr>
          ))}
        </tbody>
        <tfoot><tr><th colSpan={2}>{tl("plan.areas.total" as never)}</th><th style={{ textAlign: "right" }}>{fmt(total)}</th></tr></tfoot>
      </table>
      <p className="muted">{tl("plan.areas.help" as never)}</p>
    </div>
  );
}
