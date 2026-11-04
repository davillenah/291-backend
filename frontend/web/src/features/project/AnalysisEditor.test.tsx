import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import AnalysisEditor from "./AnalysisEditor";

const row = (tag: string, description: string, system: string, options: string[], circuit: string) => ({ tag, description, load: "2", unit: "kW", system, length: "10", group: "", topology: options[0], options, circuit });
const VIEW = { rows: [row("M-01", "Extractor", "power", ["DOL", "STAR_DELTA"], "C01"), row("S-01", "Sensor de nivel", "instrumentation", ["NA"], "C02"), row("G-01", "Tomas", "receptacles", ["SINGLE", "DOL_RCD"], "C03")], groups: [], ready: false };
const calls: { method: string; url: string; body: string }[] = [];

beforeEach(() => {
  calls.length = 0;
  vi.stubGlobal("fetch", vi.fn((url: string, init?: RequestInit) => {
    if (init?.method) calls.push({ method: init.method, url, body: String(init.body ?? "") });
    return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: () => Promise.resolve(VIEW), text: () => Promise.resolve(JSON.stringify(VIEW)) });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const show = () => render(<I18nProvider><AnalysisEditor client="ACME" code="P-1" canWrite onChanged={() => undefined} /></I18nProvider>);

describe("the analysis of loads", () => {
  it("offers the topologies of the kind of load, and a load that has none says it does not apply", async () => {
    show();
    const motor = (await screen.findByLabelText("Topología M-01")) as HTMLSelectElement;
    expect(Array.from(motor.options).map((o) => o.value)).toEqual(["DOL", "STAR_DELTA"]);
    const sensor = screen.getByLabelText("Topología S-01") as HTMLSelectElement;
    expect(sensor.options[0].textContent).toBe("NO APLICA");
    expect(sensor.disabled).toBe(true);
  });

  it("puts loads in a group and saves the groups and topologies", async () => {
    show();
    fireEvent.change(await screen.findByPlaceholderText("Nombre del grupo"), { target: { value: "Oficinas" } });
    fireEvent.click(screen.getByText("Agregar grupo"));
    fireEvent.change(screen.getByLabelText("Grupo G-01"), { target: { value: "Oficinas" } });
    fireEvent.change(screen.getByLabelText("Topología M-01"), { target: { value: "STAR_DELTA" } });
    fireEvent.click(screen.getByText("Guardar"));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(JSON.parse(calls[0].body).rows).toEqual([{ tag: "M-01", group: "", topology: "STAR_DELTA" }, { tag: "S-01", group: "", topology: "NA" }, { tag: "G-01", group: "Oficinas", topology: "SINGLE" }]);
  });

  it("starts the chain before it marks the analysis ready", async () => {
    show();
    fireEvent.click(await screen.findByText("Marcar listo para emitir"));
    await waitFor(() => expect(calls).toHaveLength(3));
    expect(calls.map((c) => c.method + " " + c.url)).toEqual(["PUT /api/projects/ACME/P-1/engineering/analysis", "POST /api/projects/ACME/P-1/sld/chain", "PUT /api/projects/ACME/P-1/engineering/analysis"]);
    expect(JSON.parse(calls[2].body).ready).toBe(true);
  });
});
