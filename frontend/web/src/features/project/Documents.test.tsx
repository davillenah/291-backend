import { useState } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import Documents, { DocList, DocTree, destination, memoGroup, useDocuments } from "./Documents";

vi.mock("./SldInput", () => ({ default: ({ part, onOpenDoc }: { part: string; onOpenDoc: (k: string) => void }) => <div>single-line data {part}<button onClick={() => onOpenDoc("circuit_list")}>open the other</button></div> }));          // the board and the diagrams have their own tests
vi.mock("./Memos", () => ({ default: ({ only }: { only?: string }) => <div>{"memos of " + only}</div> }));

const doc = (key: string, es: string, tool: string, after: string[] = [], format = "pdf") => ({ key, system: "general", type: "CAL", es, en: es, format, tool, group: format === "dxf" ? "drawings" : "calculation", after });
const CATALOG = { civil: { code: "C", systems: [{ key: "general", code: "GN", es: "General", en: "General" }, { key: "foundations", code: "CM", es: "Cimentaciones", en: "Foundations" }], documents: [{ ...doc("soil_analysis", "Estudio de suelos", "files"), group: "analysis" }, { ...doc("foundation_plan", "Plano de cimentación", "files", [], "dxf"), system: "foundations" }] }, electrical: { code: "E", systems: [{ key: "general", code: "GN", es: "General", en: "General" }], documents: [doc("calc_memo", "Memoria de cálculo", "memos"), doc("sld", "Diagrama unifilar", "sld", ["calc_memo"]), doc("tray_plan", "Plano troncal", "layout", [], "dxf"), doc("load_analysis", "Análisis de cargas y demanda", "loads"), doc("board_list", "Listado de tableros", "loads"), doc("circuit_list", "Listado de circuitos", "loads")] } };
const row = (id: string, docKey: string, name: string, status = "planned", blocked: { name: string }[] = [], format = "pdf") => ({ id, code: "P-" + id, name, discipline: "electrical", format, revision: "Rev 00", status, due: "", doc: docKey, requirement: "REQ-001", downloadable: false, overdue: false, formats: [], doc_type: "other", subject: name, order: 1, after: [], blocked_by: blocked });
const ROWS = [row("ENT-001", "calc_memo", "Memoria de cálculo", "in_review"), row("ENT-002", "sld", "Diagrama unifilar", "planned", [{ name: "Memoria de cálculo" }]), row("ENT-003", "tray_plan", "Plano troncal", "planned", [], "dxf"), row("ENT-004", "load_analysis", "Análisis de cargas y demanda"), row("ENT-005", "board_list", "Listado de tableros"), row("ENT-006", "circuit_list", "Listado de circuitos"), { ...row("ENT-101", "soil_analysis", "Estudio de suelos"), discipline: "civil" }, { ...row("ENT-102", "foundation_plan", "Plano de cimentación", "planned", [], "dxf"), discipline: "civil" }];
const DIAGRAM = { path: "electrical/PQ-01/drawing/SLD_TGBT.svg", name: "SLD_TGBT", ext: ".svg", kind: "sld", what: "diagram", discipline: "electrical", package: "PQ-01" };
const sourceOf = (id: string, doc: string) => ({ id, name: doc, doc, kind: "csv", text: "", ready: true, generated: true, path: "p.csv" });
const SOURCE = { id: "ENT-001", name: "Memoria de cálculo", kind: "markdown", text: "# Memoria", ready: true, path: "electrical/documents/docs/P-ENT-001.md" };
let BOARDS: unknown[] = [];
const puts: string[] = [];
const posts: string[] = [];
const CSV = (board: string) => ["tag;board;circuit;parent;topology", `M-01;${board};M-01;;single`, ""].join("\n");
const ANALYSIS = { id: "ENT-004", name: "Análisis de cargas y demanda", doc: "load_analysis", kind: "csv", text: "", ready: false, path: "p.csv" };

beforeEach(() => {
  puts.length = 0;
  BOARDS = [];
  posts.length = 0;
  vi.stubGlobal("fetch", vi.fn((url: string, init?: RequestInit) => {
    if (init?.method === "PUT") puts.push(String(init.body));
    if (init?.method === "POST") posts.push(url);
    const body = url.includes("/sld/boards") ? BOARDS : url.includes("/document-catalog") ? CATALOG : url.includes("/engineering/analysis") ? { rows: [{ tag: "M-01", description: "Extractor", load: "11", unit: "kW", system: "power", length: "30", group: "", topology: "DOL", options: ["DOL", "VFD"], circuit: "C01" }], groups: [], ready: false } : url.includes("/source") ? (url.includes("ENT-004") ? ANALYSIS : url.includes("ENT-005") ? sourceOf("ENT-005", "board_list") : url.includes("ENT-006") ? sourceOf("ENT-006", "circuit_list") : url.includes("ENT-003") ? { ...SOURCE, id: "ENT-003", kind: "", text: "", ready: false } : SOURCE) : url.includes("/deliverables") ? ROWS : url.includes("/engineering") ? { diagrams: [DIAGRAM], documents: [] } : {};
    return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: () => Promise.resolve(body), text: () => Promise.resolve(JSON.stringify(body)) });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const show = (panel = "") => {
  const calls = { panel: [] as string[], work: [] as string[] };
  function Work() {                                       // the right side (the list) and the middle (the work area) the way the engineering puts them together
    const [id, setId] = useState("");
    const docs = useDocuments("ACME", "P-1", "electrical", 0);
    const current = docs.rows.find((x) => x.id === id) ?? docs.rows[0];
    return <><DocList docs={docs} current={current?.id} onPick={(x) => setId(x.id)} />
      <Documents client="ACME" code="P-1" discipline="electrical" canWrite item={current} tool={docs.known.find((k) => k.key === current?.doc)?.tool ?? ""} panel={panel} onPanel={(p) => calls.panel.push(p)} onWork={(t) => calls.work.push(t)} onChanged={() => undefined} /></>;
  }
  render(<I18nProvider><Work /></I18nProvider>);
  return calls;
};

describe("Documents of a discipline: the list at one side and the work area in the middle", () => {
  it("lists only the documents that are enabled and checks the ones that are ready", async () => {
    show();
    await screen.findByText("Plano troncal");
    expect(screen.queryByText("Diagrama unifilar")).toBeNull();                       // it waits for the memo: not shown
    expect(screen.getByText("Memoria de cálculo", { selector: "span" }).closest("button")!.className).toContain("ready");
    expect(screen.queryByText("Formato")).toBeNull();                                  // no format, status, date nor work column
  });

  it("edits the text of the document and saves it, or marks it ready", async () => {
    show();
    const area = (await screen.findByRole("textbox", { name: "Memoria de cálculo" })) as HTMLTextAreaElement;
    expect(area.value).toBe("# Memoria");
    fireEvent.change(area, { target: { value: "# Cargas" } });
    fireEvent.click(screen.getByText("Guardar"));
    await waitFor(() => expect(puts).toEqual([JSON.stringify({ text: "# Cargas" })]));
    fireEvent.click(await screen.findByText("Reabrir"));
    await waitFor(() => expect(puts[1]).toBe(JSON.stringify({ text: "# Cargas", ready: false })));
  });

  it("opens the analysis of loads with its own editor", async () => {
    show();
    fireEvent.click(await screen.findByText("Análisis de cargas y demanda", { selector: "span" }));
    expect((await screen.findAllByText("Sin grupo (tablero)")).length).toBeGreaterThan(0);
    expect(screen.getByLabelText("Topología M-01")).toBeTruthy();
  });

  it("sends a drawing without its own canvas to its tool", async () => {
    const calls = show();
    fireEvent.click(await screen.findByText("Plano troncal"));
    fireEvent.click(await screen.findByText("Trabajar"));
    expect(calls.work).toEqual(["layout"]);
  });

  it("shows the tool asked for in place of the editor (the links to the files open it)", async () => {
    show("files");
    expect(await screen.findByRole("heading", { name: "Archivos" })).toBeTruthy();
    expect(screen.queryByRole("textbox", { name: "Memoria de cálculo" })).toBeNull();
  });

  it("shows the diagram data (title block and buttons) in the work area", async () => {
    show("diagram");
    expect(await screen.findByText(/single-line data diagram/)).toBeTruthy();
  });

  it("shows a memo with its own group only", async () => {
    show("memos");
    expect(await screen.findByText("memos of boards")).toBeTruthy();
    expect(screen.queryByText("memos of lighting")).toBeNull();
  });

  it("shows the board list and the circuit list apart, each one pointing to the other", async () => {
    const calls = { docs: [] as string[] };
    function Pair() {
      const [id, setId] = useState("");
      const docs = useDocuments("ACME", "P-1", "electrical", 0);
      const current = docs.rows.find((x) => x.id === id) ?? docs.rows[0];
      return <><DocList docs={docs} current={current?.id} onPick={(x) => setId(x.id)} />
        <Documents client="ACME" code="P-1" discipline="electrical" canWrite item={current} tool="loads" panel="" onPanel={() => undefined} onWork={() => undefined} onChanged={() => undefined} onOpenDoc={(k) => calls.docs.push(k)} /></>;
    }
    render(<I18nProvider><Pair /></I18nProvider>);
    fireEvent.click(await screen.findByText("Listado de tableros", { selector: "span" }));
    expect(await screen.findByText(/single-line data boards/)).toBeTruthy();
    fireEvent.click(screen.getByText("open the other"));
    expect(calls.docs).toEqual(["circuit_list"]);
    fireEvent.click(screen.getByText("Listado de circuitos", { selector: "span" }));
    expect(await screen.findByText(/single-line data circuits/)).toBeTruthy();
  });

  it("groups the documents (analysis, calculation, drawings...) and lists the diagrams the platform generated with the drawings", async () => {
    const picked: string[] = [];
    function Grouped() {
      const docs = useDocuments("ACME", "P-1", "electrical", 0);
      return <DocList docs={docs} onPick={() => undefined} onPickFile={(f) => picked.push(f.path)} />;
    }
    render(<I18nProvider><Grouped /></I18nProvider>);
    await screen.findByText("Plano troncal");
    for (const g of ["Cálculo", "Planos y diagramas"]) expect(screen.getByRole("group", { name: g })).toBeTruthy();
    const drawings = screen.getByRole("group", { name: "Planos y diagramas" });
    expect(drawings.textContent).toContain("Plano troncal");
    fireEvent.click(drawings.querySelectorAll("button")[1]);                                          // after the plan: the diagram of the board
    expect(picked).toEqual([DIAGRAM.path]);
  });

  it("lists the memo and the summary of each board as their own documents, in place of the generic memo", async () => {
    BOARDS = [{ id: "tgbt", name: "TGBT", circuits: 2, state: "idle" }, { id: "asdas", name: "asdas", circuits: 0, state: "idle" }];
    const memos: string[] = [];
    function Memos() {
      const docs = useDocuments("ACME", "P-1", "electrical", 0);
      return <DocList docs={docs} onPick={() => undefined} onPickMemo={(b, kind) => memos.push(kind + b.name)} />;
    }
    render(<I18nProvider><Memos /></I18nProvider>);
    fireEvent.click(await screen.findByText("Memoria de cálculo TGBT"));
    fireEvent.click(screen.getByText("Síntesis de proyecto asdas"));
    expect(memos).toEqual(["MCTGBT", "SPasdas"]);
    expect(screen.getByText("Memoria de cálculo asdas")).toBeTruthy();
    expect(screen.queryByText("Memoria de cálculo", { selector: "span" })).toBeNull();                    // the generic one is gone: there is one per board
  });

  it("gives each memo its group", () => {
    expect(memoGroup("lighting_calc")).toBe("lighting");
    expect(memoGroup("receptacles_calc")).toBe("receptacles");
    expect(memoGroup("calc_memo")).toBe("boards");
  });

  it("opens a plan in its canvas, a single-line diagram in its data, a memo in its generators and a text in the editor", () => {
    const known = CATALOG.electrical.documents;
    const plan = ROWS[2];
    expect(destination(plan as never, known as never)).toBe("layout");
    expect(destination({ ...plan, doc: "sld" } as never, known as never)).toBe("diagram");
    expect(destination(ROWS[0] as never, known as never)).toBe("memos");          // a memo opens its generators
    expect(destination(ROWS[3] as never, known as never)).toBe("documents");
  });

  it("puts every discipline at the right as a part that opens, with the systems and the groups of its documents inside", async () => {
    const picks: string[] = [];
    function Tree() {
      return <DocTree client="ACME" code="P-1" disciplines={["civil", "electrical"]} rev={0} active="civil" onOpen={() => undefined} onPick={(d, x) => picks.push(`${d}:${x.doc}`)} onPickFile={() => undefined} onPickMemo={() => undefined} />;
    }
    render(<I18nProvider><Tree /></I18nProvider>);
    const civil = await screen.findByRole("button", { name: /Civil/ });
    expect(civil.getAttribute("aria-expanded")).toBe("true");                                           // the active one starts open
    expect(screen.getByRole("button", { name: /Eléctrica/ }).getAttribute("aria-expanded")).toBe("false");
    expect(await screen.findByRole("button", { name: /Cimentaciones/ })).toBeTruthy();                   // a discipline with several systems: a part for each...
    expect(screen.getByRole("group", { name: "Análisis" })).toBeTruthy();                                 // ...and the groups inside
    fireEvent.click(screen.getByText("Plano de cimentación"));
    expect(picks).toEqual(["civil:foundation_plan"]);
    fireEvent.click(screen.getByRole("button", { name: /Cimentaciones/ }));                               // a system closes
    expect(screen.queryByText("Plano de cimentación")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Eléctrica/ }));                                   // another discipline opens
    expect(await screen.findByText("Plano troncal")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Civil/ }));                                       // and the first one closes
    expect(screen.queryByText("Estudio de suelos")).toBeNull();
  });
});
