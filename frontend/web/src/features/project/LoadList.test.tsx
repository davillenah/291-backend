import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import LoadList from "./LoadList";

let boards: { name: string; status: string }[] = [{ name: "TGBT", status: "new" }];
const VIEW = () => ({ rows: [{ tag: "M-01", description: "Extractor", load: "11", unit: "kW", system: "power", length: "0", board: "TGBT" }], boards, units: ["A", "W", "kW", "HP"], systems: ["lighting", "power", "general"] });
const puts: string[] = [];
const posts: string[] = [];

beforeEach(() => {
  puts.length = 0;
  posts.length = 0;
  boards = [{ name: "TGBT", status: "new" }];
  vi.stubGlobal("fetch", vi.fn((_url: string, init?: RequestInit) => {
    if (init?.method === "PUT") puts.push(String(init.body));
    if (init?.method === "POST") posts.push(_url);
    return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: () => Promise.resolve(VIEW()), text: () => Promise.resolve(JSON.stringify(VIEW())) });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const show = (canWrite = true) => render(<I18nProvider><LoadList base="/app/projects/ACME/P-1" canWrite={canWrite} /></I18nProvider>);

describe("the load list in the input data", () => {
  it("shows the loads with their consumption, unit and kind", async () => {
    show();
    expect(((await screen.findByLabelText("Descripción de la carga 1")) as HTMLInputElement).value).toBe("Extractor");
    expect((screen.getByLabelText("Unidad 1") as HTMLSelectElement).value).toBe("kW");
    expect((screen.getByLabelText("Tipo 1") as HTMLSelectElement).value).toBe("power");
  });

  it("adds a load and saves the whole list", async () => {
    show();
    fireEvent.click(await screen.findByText("Agregar carga"));
    fireEvent.change(screen.getByLabelText("Descripción de la carga 2"), { target: { value: "Luminarias" } });
    fireEvent.change(screen.getByLabelText("Consumo 2"), { target: { value: "1,5" } });
    fireEvent.change(screen.getByLabelText("Tipo 2"), { target: { value: "lighting" } });
    fireEvent.click(screen.getByText("Guardar listado"));
    await waitFor(() => expect(puts).toHaveLength(1));
    const rows = JSON.parse(puts[0]).rows;
    expect(rows[1]).toEqual({ tag: "", description: "Luminarias", load: "1,5", unit: "kW", system: "lighting", length: "0", board: "TGBT" });
    expect(JSON.parse(puts[0]).boards).toEqual([{ name: "TGBT", status: "new" }]);
    await waitFor(() => expect(posts).toEqual(["/api/projects/ACME/P-1/sld/boards/sync"]));          // the boards that were declared are made and the board list is made
  });

  it("asks whether the board is new or existing, and its name, before any load is entered", async () => {
    boards = [];
    show();
    await screen.findByText("Crear tablero");
    expect((screen.getByText("Agregar carga") as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByText("Crear tablero"));
    fireEvent.change(screen.getByLabelText("Nombre del tablero 1"), { target: { value: "TDS-01" } });
    fireEvent.change(screen.getByLabelText("Estado del tablero 1"), { target: { value: "existing" } });
    fireEvent.click(screen.getByText("Guardar listado"));
    await waitFor(() => expect(puts).toHaveLength(1));
    expect(JSON.parse(puts[0]).boards).toEqual([{ name: "TDS-01", status: "existing" }]);
  });

  it("only reads when the person cannot write", async () => {
    show(false);
    await screen.findByLabelText("Descripción de la carga 1");
    expect(screen.queryByText("Guardar listado")).toBeNull();
  });
});
