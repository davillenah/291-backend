import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import MemoDoc from "./MemoDoc";

const BOARD = { id: "tgbt", name: "TGBT", voltage_v: 380, system: "TN-S", icc_ka: 10, circuits: 2, supplied_from: "", supply_tag: "", state: "idle" };
let memo: unknown;
const posts: string[] = [];

function reply(body: unknown) {
  return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: () => Promise.resolve(body), text: () => Promise.resolve(JSON.stringify(body)) });
}

beforeEach(() => {
  posts.length = 0;
  memo = { available: true, stale: false, files: ["docs/TGBT_MC.md", "docs/TGBT_SP.md"], paths: ["electrical/PQ-01/docs/TGBT_MC.md", "electrical/PQ-01/docs/TGBT_SP.md"], memo: null };
  vi.stubGlobal("fetch", vi.fn((url: string, init?: { method?: string }) => {
    if (init?.method === "POST") posts.push(url);
    if (url.includes("/sld/memo")) return reply(memo);
    if (url.includes("/engineering/text")) return reply({ format: "text", text: url.includes("_SP.md") ? "# Síntesis de proyecto\n\nUna página." : "# Memoria de Cálculo — Tablero TGBT\n\n## 2. Datos generales\n\n| Dato | Valor |\n|---|---|\n| Tensión | 380,0 V |\n\n1. Primero\n2. Segundo" });
    return reply({});
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const show = (kind: "MC" | "SP" = "MC", canWrite = true) => render(<I18nProvider><MemoDoc client="ACME" code="P-1" board={BOARD} kind={kind} canWrite={canWrite} /></I18nProvider>);

describe("the memo of a board, read as a page", () => {
  it("shows the template of the memo in the Markdown viewer (headings, table, numbered list)", async () => {
    show();
    expect(await screen.findByRole("heading", { name: "Memoria de Cálculo — Tablero TGBT" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "2. Datos generales" })).toBeTruthy();
    expect(screen.getByText("380,0 V")).toBeTruthy();
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
  });

  it("shows the summary when that is the document chosen", async () => {
    show("SP");
    expect(await screen.findByRole("heading", { name: "Síntesis de proyecto" })).toBeTruthy();
  });

  it("says it makes itself when there is no memo yet, and asks the server to look", async () => {
    memo = { available: false, stale: false, files: [], paths: [], memo: null };
    show();
    expect(await screen.findByText(/se genera sola/)).toBeTruthy();
    expect(posts.some((u) => u.endsWith("/sld/auto"))).toBe(true);
  });

  it("does not ask anything when the person cannot write", async () => {
    show("MC", false);
    await screen.findByRole("heading", { name: "Memoria de Cálculo — Tablero TGBT" });
    expect(posts).toHaveLength(0);
  });
});
