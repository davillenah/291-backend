import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import TypicalsEditor from "./TypicalsEditor";

const GROUP = { name: { es: "Grupo: 1 diferencial + termomagnéticas", en: "Group" }, count: 10, max: 40, parent: { description: { es: "Grupo con diferencial", en: "Group with differential" } },
                child: { description: { es: "Circuito", en: "Circuit" }, system: "receptacles", topology: "SINGLE", load: 2.2, unit: "kW", length_m: 15 } };
const MOTOR = { name: { es: "Motor", en: "Motor" }, count: 1, max: 1, child: { description: { es: "Motor", en: "Motor" }, system: "power", topology: "DOL_OL", load: 7.5, unit: "kW", length_m: 30 } };
const VIEW = { typicals: { "group-differential": GROUP, "motor-dol": MOTOR }, default: {}, inherits: "the platform", changed: [], options: { units: ["kW", "HP"], systems: ["receptacles", "power"], topologies: ["SINGLE", "DOL_OL"] } };
const calls: { method: string; url: string; body: string }[] = [];

beforeEach(() => {
  calls.length = 0;
  vi.stubGlobal("fetch", vi.fn((url: string, init?: RequestInit) => {
    calls.push({ method: init?.method ?? "GET", url, body: String(init?.body ?? "") });
    return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: () => Promise.resolve(VIEW), text: () => Promise.resolve(JSON.stringify(VIEW)) });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("the typical circuits of the organization", () => {
  it("shows the standardized circuits, with a differential and ten circuit breakers as the group one", async () => {
    render(<I18nProvider><TypicalsEditor write /></I18nProvider>);
    expect(((await screen.findByLabelText("Cantidad por defecto group-differential")) as HTMLInputElement).value).toBe("10");
    expect((screen.getByLabelText("Con diferencial de grupo group-differential") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("Con diferencial de grupo motor-dol") as HTMLInputElement).checked).toBe(false);
  });

  it("changes one, adds another and removes a third, and saves only what the organization means", async () => {
    render(<I18nProvider><TypicalsEditor write /></I18nProvider>);
    fireEvent.change(await screen.findByLabelText("Cantidad por defecto group-differential"), { target: { value: "12" } });
    fireEvent.click(screen.getByText("Agregar circuito típico"));
    fireEvent.click(screen.getAllByText("Quitar")[1]);                                                      // the motor
    fireEvent.click(screen.getByText("Guardar"));
    await waitFor(() => expect(calls.some((c) => c.method === "PUT")).toBe(true));
    const body = JSON.parse(calls.find((c) => c.method === "PUT")!.body).typicals;
    expect(body["group-differential"].count).toBe(12);
    expect(body["motor-dol"]).toBeNull();                                                                   // removing is saying so
    expect(Object.keys(body)).toContain("custom");
  });

  it("goes back to the platform's", async () => {
    render(<I18nProvider><TypicalsEditor write /></I18nProvider>);
    fireEvent.click(await screen.findByText("Volver a los de la plataforma"));
    await waitFor(() => expect(calls.some((c) => c.method === "DELETE")).toBe(true));
  });

  it("only reads for someone who cannot write", async () => {
    render(<I18nProvider><TypicalsEditor write={false} /></I18nProvider>);
    await screen.findByLabelText("Cantidad por defecto group-differential");
    expect(screen.queryByText("Guardar")).toBeNull();
  });
});
