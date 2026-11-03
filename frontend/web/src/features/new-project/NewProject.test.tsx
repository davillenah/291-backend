import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider, NewProject } from "@epc/ui";

const OPTIONS = {
  jurisdictions: [{ id: "AR", name: "Argentina", default_locale: "es-AR", status: "active", disciplines: ["architecture", "civil", "electrical"] }],
  methodologies: [{ id: "pm2", name: "PM2", available: true }],
  locales: ["es", "en"],
  phases: ["IC", "ASB"],
};
const COMPLETE = { id: "FORD", name: "Ford Argentina S.A.C.", tax_id: "30-67851968-1", email: "", website: "", address: "", has_logo: false };
const WITH_NAMING = { ...COMPLETE, id: "GM", name: "General Motors", naming_custom: true, naming: { template: "{task}-{area}-{so}-{disc}-{type}-{number}_{description}", disciplines: {}, types: {}, number_digits: 3 } };
const INCOMPLETE = { id: "DELTA", name: "Química Delta", tax_id: "", email: "", website: "", address: "", has_logo: false };

let clients: unknown[] = [];
let posted: { url: string; body: Record<string, unknown> }[] = [];

function reply(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, headers: { get: () => "application/json" }, json: () => Promise.resolve(body), text: () => Promise.resolve(JSON.stringify(body)) });
}

beforeEach(() => {
  posted = [];
  vi.stubGlobal("fetch", vi.fn((url: string, init?: { method?: string; body?: string }) => {
    if (init?.method === "POST" || init?.method === "PUT") {
      posted.push({ url, body: JSON.parse(init.body ?? "{}") });
      return reply({ id: "FORD/P-1", client: "FORD", code: "P-1" }, 201);
    }
    if (url.includes("/projects/options")) return reply(OPTIONS);
    if (url.includes("/data/clients")) return reply(clients);
    if (url.includes("/data/issuers")) return reply([]);
    return reply({});
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const show = (onCreated = vi.fn()) => render(<I18nProvider><NewProject onCreated={onCreated} onCancel={() => undefined} /></I18nProvider>);

describe("New project", () => {
  it("offers Architecture, checked by default, and the languages by their whole name", async () => {
    clients = [COMPLETE];
    show();
    const arch = (await screen.findByLabelText("Arquitectura")) as HTMLInputElement;
    expect(arch.checked).toBe(true);
    expect((screen.getByLabelText("Eléctrica") as HTMLInputElement).checked).toBe(false);
    expect(screen.getByText("Español")).toBeTruthy();
    expect(screen.getByText("Inglés")).toBeTruthy();
    expect(screen.queryByText("es-AR")).toBeNull();
  });

  it("has no free text for the client: it is chosen among the registered ones", async () => {
    clients = [COMPLETE];
    show();
    await screen.findByText("FORD · Ford Argentina S.A.C.");
    expect(screen.queryByText("Sigla del cliente")).toBeNull();
  });

  it("does not create the project without a client, and says to register one when there is none", async () => {
    clients = [];
    show();
    expect(await screen.findByText("Todavía no hay clientes: registra uno primero.")).toBeTruthy();
    fireEvent.click(screen.getByText("Crear proyecto"));
    expect(await screen.findByText("Elige un cliente registrado.")).toBeTruthy();
    expect(posted).toEqual([]);
  });

  it("does not create the project for a client whose data is incomplete", async () => {
    clients = [INCOMPLETE];
    show();
    const pick = (await screen.findByDisplayValue("(elegir un cliente)")) as HTMLSelectElement;
    fireEvent.change(pick, { target: { value: "DELTA" } });
    fireEvent.change(screen.getAllByRole("textbox")[0], { target: { value: "P-1" } });
    fireEvent.click(screen.getByText("Crear proyecto"));
    expect(await screen.findByText(/no tiene todos sus datos/)).toBeTruthy();
    expect(posted).toEqual([]);
  });

  it("creates the project of a registered client with its code, Spanish and Architecture", async () => {
    clients = [COMPLETE];
    const created = vi.fn();
    show(created);
    const pick = (await screen.findByDisplayValue("(elegir un cliente)")) as HTMLSelectElement;
    fireEvent.change(pick, { target: { value: "FORD" } });
    fireEvent.change(screen.getAllByRole("textbox")[0], { target: { value: "P-1" } });
    fireEvent.click(screen.getByText("Crear proyecto"));
    await waitFor(() => expect(created).toHaveBeenCalled());
    const body = posted.find((p) => p.url.endsWith("/projects"))!.body;
    expect(body).toMatchObject({ client_code: "FORD", client_name: "Ford Argentina S.A.C.", project_code: "P-1", locale: "es", disciplines: ["architecture"] });
    expect(posted.some((p) => p.url.includes("/data/clients"))).toBe(false);          // the client was registered before: nothing is registered from here
  });

  it("asks for the task, the area and the order when the client has its own naming, and saves them with the project", async () => {
    clients = [WITH_NAMING];
    show();
    const pick = (await screen.findByDisplayValue("(elegir un cliente)")) as HTMLSelectElement;
    fireEvent.change(pick, { target: { value: "GM" } });
    fireEvent.change(screen.getByLabelText(/^Código del proyecto/), { target: { value: "P-1" } });
    fireEvent.click(screen.getByText("Crear proyecto"));
    expect((await screen.findAllByText("Obligatorio")).length).toBeGreaterThan(0);                  // the three fields are asked for
    expect(posted).toEqual([]);
    fireEvent.change(screen.getByLabelText(/^Tarea/), { target: { value: "2015" } });
    fireEvent.change(screen.getByLabelText(/^Área/), { target: { value: "111" } });
    fireEvent.change(screen.getByLabelText(/^Orden/), { target: { value: "SO657523" } });
    fireEvent.click(screen.getByText("Crear proyecto"));
    await waitFor(() => expect(posted.some((p) => p.url.endsWith("/naming"))).toBe(true));
    expect(posted.find((p) => p.url.endsWith("/naming"))!.body).toEqual({ values: { task: "2015", area: "111", so: "SO657523" } });
  });

  it("does not ask for them when the client uses the standard naming", async () => {
    clients = [COMPLETE];
    show();
    await screen.findByText("FORD · Ford Argentina S.A.C.");
    expect(screen.queryByLabelText(/^Tarea/)).toBeNull();
  });
});

