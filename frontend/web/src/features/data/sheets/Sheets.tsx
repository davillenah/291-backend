import { useState } from "react";
import { Key, useI18n } from "@epc/ui";
import DrawingStyleEditor from "./DrawingStyleEditor";
import SheetEditor from "./SheetEditor";

/** The sheets and the drawing style of the organization (Data > Sheets): the title block and the frame of each format, and the pens and text heights of the drawings. */
export default function Sheets({ write }: { write: boolean }) {
  const { t } = useI18n();
  const [part, setPart] = useState<"sheet" | "style">("sheet");
  return (
    <div>
      <div className="row" role="tablist" style={{ gap: 4 }}>
        {(["sheet", "style"] as const).map((p) => <button key={p} role="tab" aria-selected={part === p} className={part === p ? "on" : ""} onClick={() => setPart(p)}>{t(("sheets.tab." + p) as Key)}</button>)}
      </div>
      {part === "sheet" ? <SheetEditor write={write} /> : <DrawingStyleEditor write={write} />}
    </div>
  );
}
