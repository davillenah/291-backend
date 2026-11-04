import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import Documents from "./Documents";

const doc = (key: string, es: string, tool: string, after: string[] = []) => ({ key, system: "general", type: "CAL", es, en: es, format: "pdf", tool, group: "calculation", after });
const CATALOG = { electrical: { code: "E", systems: [{ key: "general", code: "GN", es: "General", en: "General" }], documents: [doc("calc_memo", "Memoria de cálculo", "memos"), doc("sld", "Diagrama unifilar", "sld", ["calc_memo"]), doc("tray_plan", "Plano troncal", "layout")] } };
const row = (id: string, docKey: string, name: string, blocked: { name: string }[] = []) => ({ id, code: "P-" + id, name, discipline: "electrical", format: "pdf", revision: "Rev 00", status: "planned", due: "", doc: docKey, requirement: "REQ-001", downloadable: false, overdue: false, formats: [], doc_type: "other", subject: name, order: 1, after: [], blocked_by: blocked });
const ROWS = [row("ENT-001", "calc_memo", "Memoria de cálculo"), row("ENT-002", "sld", "Diagrama unifilar", [{ name: "Memoria de cálculo" }]), row("ENT-003", "tray_plan", "Plano troncal")];

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn((url: string) => {
    const body = url.includes("/document-catalog") ? CATALOG : url.includes("/deliverables") ? ROWS : url.includes("/engineering") ? { diagrams: [], documents: [] } : {};
    return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: () => Promise.resolve(body), text: () => Promise.resolve(JSON.stringify(body)) });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const show = (panel = "") => {
  const calls = { panel: [] as string[], work: [] as string[] };
  render(<I18nProvider><Documents client="ACME" code="P-1" discipline="electrical" canWrite panel={panel} onPanel={(p) => calls.panel.push(p)} onWork={(t) => calls.work.push(t)} /></I18nProvider>);
  return calls;
};

describe("Documents of a discipline: the list and, below, the memos or the files of the project", () => {
  it("opens the memos below the list for a document that is made there, and sends a drawing to its own screen", async () => {
    const calls = show();
    await screen.findByText("Plano troncal");
    const work = screen.getAllByText("Trabajar");
    fireEvent.click(work[0]);                                         // the calculation memo
    fireEvent.click(work[2]);                                         // the trunk plan
    expect(calls.panel).toEqual(["memos"]);
    expect(calls.work).toEqual(["layout"]);
  });

  it("does not let work on a document that waits for another", async () => {
    show();
    await screen.findByText("Diagrama unifilar");
    const work = screen.getAllByText("Trabajar") as HTMLButtonElement[];
    expect(work.map((b) => b.disabled)).toEqual([false, true, false]);
    expect(screen.getByText(/Primero falta: Memoria de cálculo/)).toBeTruthy();
  });

  it("opens and closes the files of the project", async () => {
    const calls = show();
    fireEvent.click(await screen.findByText("Archivos del proyecto"));
    expect(calls.panel).toEqual(["files"]);
  });

  it("shows the files panel when it is asked for (the links to the files open it)", async () => {
    show("files");
    expect(await screen.findByText("Cerrar panel")).toBeTruthy();
    expect((await screen.findAllByText("Archivos")).length).toBeGreaterThan(0);
  });
});
