import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import Requirements from "./Requirements";

const REQS = [
  { id: "REQ-001", statement: "Memoria de cálculo eléctrica", type: "documental", deliverable: "calculation", priority: "alta", discipline: "electrical", acceptance: ["Firmada"], open_questions: ["¿Qué tablero?"], answered_questions: [], source_titles: [], status: "abierto", origin: "manual", checklist: [{ text: "Cargas", done: true }], description: "Según AEA" },
  { id: "REQ-002", statement: "Planos de planta", type: "documental", deliverable: "drawings", priority: "media", discipline: "architecture", acceptance: [], open_questions: [], answered_questions: [], source_titles: [], status: "definido", origin: "claude" },
  { id: "REQ-005", statement: "Plano baseline", type: "documental", priority: "media", discipline: "architecture", acceptance: [], open_questions: [], answered_questions: [], source_titles: [], status: "definido", origin: "manual", documents: ["floor_plan"], checklist: [{ text: "Aprobado", done: false }],
    baseline: { version: 2, at: "2026-11-04T10:00:00", by: "Ana" }, history: [{ at: "2026-11-04T10:00:00", by: "Ana", action: "baselined", version: 2 }],
    change_requests: [{ rfc: "RFC-001", patch: { priority: "alta" }, status: "open", by: "Luis", at: "2026-11-04T11:00:00", justification: "Lo pidió el cliente" }] },
  { id: "REQ-003", statement: "Acceso remoto", type: "funcional", priority: "baja", discipline: "general", acceptance: [], open_questions: [], answered_questions: [], source_titles: [], status: "definido", origin: "claude" },
];
const G = [{ key: "general", code: "GN", es: "General", en: "General" }];
const doc = (key: string, es: string, group: string, after: string[] = [], system = "general") => ({ key, system, type: "PLN", es, en: es, format: group === "analysis" ? "pdf" : "dxf", tool: "files", group, after });
const CATALOG = {
  architecture: { code: "A", systems: G, documents: [doc("program", "Análisis del programa", "analysis"), doc("floor_plan", "Plano de planta", "drawings"), doc("sections", "Cortes", "drawings", ["floor_plan"])] },
  electrical: { code: "E", systems: [...G, { key: "lighting", code: "LG", es: "Iluminación", en: "Lighting" }], documents: [doc("sld", "Diagrama unifilar", "drawings")] },
};
let sent: { url: string; method: string; body: Record<string, unknown> }[] = [];

function reply(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, headers: { get: () => "application/json" }, json: () => Promise.resolve(body), text: () => Promise.resolve(JSON.stringify(body)) });
}

beforeEach(() => {
  sent = [];
  vi.stubGlobal("fetch", vi.fn((url: string, init?: { method?: string; body?: string }) => {
    const method = init?.method ?? "GET";
    if (method !== "GET") { sent.push({ url, method, body: init?.body ? JSON.parse(init.body) : {} }); return reply({ ...REQS[0], id: "REQ-004" }, method === "POST" ? 201 : 200); }
    if (url.includes("/document-catalog")) return reply(CATALOG);
    if (url.includes("/requirements")) return reply(REQS);
    return reply([]);
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const show = (canWrite = true) => render(<I18nProvider><Requirements canWrite={canWrite} base="/app/projects/ACME/P-1" rev={0} onChange={() => undefined} disciplines={["architecture", "electrical"]} /></I18nProvider>);

describe("Requirements: disciplines on the left, the work in the middle, the kinds on the right", () => {
  it("lists the requirements and filters them by discipline", async () => {
    show();
    await screen.findByText("Memoria de cálculo eléctrica");
    const left = screen.getByRole("navigation", { name: "Disciplinas" });
    fireEvent.click(within(left).getByText("Arquitectura"));
    expect(screen.queryByText("Memoria de cálculo eléctrica")).toBeNull();
    expect(screen.getByText("Planos de planta")).toBeTruthy();
  });

  it("filters by the kind of requirement, with the deliverables under Entregables", async () => {
    show();
    await screen.findByText("Acceso remoto");
    const right = screen.getByRole("navigation", { name: "Tipos de requisito" });
    fireEvent.click(within(right).getByText("Memorias de cálculo"));
    expect(screen.getByText("Memoria de cálculo eléctrica")).toBeTruthy();
    expect(screen.queryByText("Acceso remoto")).toBeNull();
    expect(screen.queryByText("Planos de planta")).toBeNull();
  });

  it("opens a requirement with its description, checklist, how it is verified and its open questions", async () => {
    show();
    fireEvent.click(await screen.findByText("Memoria de cálculo eléctrica"));
    expect(await screen.findByDisplayValue("Según AEA")).toBeTruthy();
    expect(screen.getByDisplayValue("Cargas")).toBeTruthy();
    expect(screen.getByDisplayValue("Firmada")).toBeTruthy();
    expect(screen.getAllByText(/¿Qué tablero\?/).length).toBeGreaterThan(0);
  });

  it("writes a requirement by hand", async () => {
    show();
    await screen.findByText("Acceso remoto");
    fireEvent.click(screen.getByText("+ Nuevo requisito"));
    fireEvent.change(await screen.findByLabelText("Requisito (enunciado)"), { target: { value: "Los planos se entregan en DXF" } });
    fireEvent.click(screen.getByText("Agregar ítem"));
    fireEvent.click(screen.getByText("Agregar pregunta abierta"));
    fireEvent.click(screen.getByText("Guardar requisito"));
    await waitFor(() => expect(sent.length).toBeGreaterThan(0));
    const post = sent.find((s) => s.method === "POST")!;
    expect(post.url.endsWith("/requirements")).toBe(true);
    expect(post.body).toMatchObject({ statement: "Los planos se entregan en DXF", type: "funcional", priority: "media" });
  });

  it("lists the documents of the discipline under a deliverable requirement and sends the ones ticked", async () => {
    show();
    fireEvent.click(await screen.findByText("Planos de planta"));
    expect(screen.queryByText("Diagrama unifilar")).toBeNull();               // only the documents of Architecture
    await screen.findByText("Cortes");                                          // the catalog has come
    const heads = screen.getAllByRole("heading", { level: 5 }).map((h) => h.textContent);
    expect(heads).toEqual(["Análisis", "Planos"]);                              // by group, in the order of the work
    fireEvent.click((await screen.findByText("Cortes")).previousElementSibling as HTMLElement);          // the sections come after the floor plan: it is ticked with them
    fireEvent.click(screen.getByText("Guardar requisito"));
    await waitFor(() => expect(sent.length).toBeGreaterThan(0));
    expect(sent[0].method).toBe("PUT");
    expect(sent[0].body).toMatchObject({ discipline: "architecture", documents: ["floor_plan", "sections"] });
  });

  it("shows a baseline requirement locked: no save, the change is asked for with its reason and decided", async () => {
    show();
    fireEvent.click(await screen.findByText("Plano baseline"));
    expect((await screen.findAllByText("Línea base v2")).length).toBeGreaterThan(0);                  // in the badge and in the trail
    expect(screen.queryByText("Guardar requisito")).toBeNull();
    expect(screen.queryByText("Eliminar")).toBeNull();
    expect(screen.getByText("Trazabilidad")).toBeTruthy();
    fireEvent.click(screen.getByText("Aprobado").previousElementSibling as HTMLElement);                 // verification goes on
    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0].url.endsWith("/requirements/REQ-005/checklist")).toBe(true);
    expect(sent[0].body).toEqual({ index: 0, done: true });
    fireEvent.change(screen.getByLabelText("Nota de la decisión"), { target: { value: "Evaluado" } });
    fireEvent.click(screen.getByText("Aprobar"));
    await waitFor(() => expect(sent.length).toBe(2));
    expect(sent[1].url.endsWith("/requirements/REQ-005/changes/RFC-001/decision")).toBe(true);
    expect(sent[1].body).toEqual({ decision: "approved", note: "Evaluado" });
  });

  it("asks for a change to a baseline with a reason", async () => {
    show();
    fireEvent.click(await screen.findByText("Plano baseline"));
    fireEvent.click(await screen.findByText("Solicitar cambio"));
    const send = screen.getByText("Enviar solicitud de cambio") as HTMLButtonElement;
    expect(send.disabled).toBe(true);                                                                    // the reason is required
    fireEvent.change(screen.getByLabelText("Justificación del cambio"), { target: { value: "Cambió el alcance" } });
    fireEvent.change(screen.getAllByRole("combobox")[2], { target: { value: "alta" } });
    fireEvent.click(send);
    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0].url.endsWith("/requirements/REQ-005/changes")).toBe(true);
    expect(sent[0].body).toMatchObject({ justification: "Cambió el alcance", patch: { priority: "alta", statement: "Plano baseline" } });
  });

  it("only reads when the person may not write", async () => {
    show(false);
    fireEvent.click(await screen.findByText("Memoria de cálculo eléctrica"));
    expect(screen.queryByText("+ Nuevo requisito")).toBeNull();
    expect(screen.queryByText("Guardar requisito")).toBeNull();
    expect(await screen.findByText("Según AEA")).toBeTruthy();
  });
});
