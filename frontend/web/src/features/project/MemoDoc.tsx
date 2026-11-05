import { useEffect, useState } from "react";
import { Badge, BoardMemoView, BoardRow, EngText, Markdown, State, api, useApi, useI18n } from "@epc/ui";

export type MemoKind = "MC" | "SP";          // the calculation memo and the project summary of a board

/** The memo (or the summary) of one board, read as a page: the template as the platform made it, in a Markdown viewer. It makes itself when the information is complete, so there is nothing to ask for here. */
export default function MemoDoc({ client, code, board, kind, canWrite }: { client: string; code: string; board: BoardRow; kind: MemoKind; canWrite: boolean }) {
  const { t } = useI18n();
  const base = `/projects/${client}/${code}`;
  const [rev, setRev] = useState(0);
  const [tries, setTries] = useState(0);
  const memo = useApi<BoardMemoView>(`${base}/sld/memo?board=${encodeURIComponent(board.id)}&r=${rev}`);
  const path = memo.data?.paths?.find((p) => p.endsWith(`_${kind}.md`));
  const text = useApi<EngText>(path ? `${base}/engineering/text?path=${encodeURIComponent(path)}&r=${rev}` : null);
  const ready = !!memo.data?.available && !memo.data.stale;
  useEffect(() => {                                              // what fell behind is made by the server; here it is only asked to look
    if (canWrite) api(`${base}/sld/auto`, { method: "POST" }).then(() => setTries(15)).catch(() => undefined);
  }, [base, canWrite, board.id]);
  useEffect(() => {
    if (ready || tries === 0) return;
    const id = window.setTimeout(() => { setTries((n) => n - 1); setRev((n) => n + 1); }, 2500);
    return () => window.clearTimeout(id);
  }, [ready, tries, rev]);
  if (!memo.data) return <State loading={memo.loading} error={memo.error} />;
  const body = text.data?.format === "text" ? text.data.text : "";
  return (
    <>
      <div className="row" style={{ gap: 8, alignItems: "center" }}>
        <Badge tone={ready ? "ok" : "warn"}>{ready ? "✓" : "…"} {board.name}</Badge>
        {memo.data.available && memo.data.stale && <span className="muted small">{t("eng.memo.stale")}</span>}
      </div>
      {body ? <article className="mdpaper"><Markdown text={body} /></article> : <div className="state">{t("eng.memo.pending")}</div>}
    </>
  );
}
