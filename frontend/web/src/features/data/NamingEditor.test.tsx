import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { I18nProvider, NamingConfig } from "@epc/ui";
import NamingEditor from "./NamingEditor";
import { DEFAULTS } from "./naming";

afterEach(cleanup);

function Harness({ start, errors = {} }: { start: NamingConfig | null; errors?: Record<string, string> }) {
  const [v, setV] = useState<NamingConfig | null>(start);
  return <I18nProvider><NamingEditor value={v} onChange={setV} errors={errors} /><output aria-label="state">{v ? "custom" : "standard"}</output></I18nProvider>;
}

describe("the naming editor of a client", () => {
  it("shows the standard with its example until something is changed", () => {
    render(<Harness start={null} />);
    expect(screen.getByLabelText("Ejemplo").textContent).toBe("2015-111-SO657523-E-SLD-001_CONEXIONES_DE_LUMINARIAS");
    expect(screen.getByLabelText("state").textContent).toBe("standard");
  });

  it("becomes the client's own when the template is changed, and the example follows", () => {
    render(<Harness start={null} />);
    fireEvent.change(screen.getByLabelText("Plantilla"), { target: { value: "{task}-{disc}-{number}" } });
    expect(screen.getByLabelText("state").textContent).toBe("custom");
    expect(screen.getByLabelText("Ejemplo").textContent).toBe("2015-E-001");
  });

  it("adds a field to the template with a click", () => {
    render(<Harness start={{ ...DEFAULTS, template: "{number}" }} />);
    fireEvent.click(screen.getByTitle("{description}"));
    expect((screen.getByLabelText("Plantilla") as HTMLInputElement).value).toBe("{number}{description}");
  });

  it("changes the code of a discipline", () => {
    render(<Harness start={null} />);
    fireEvent.change(screen.getByLabelText("Eléctrica"), { target: { value: "ele" } });
    expect(screen.getByLabelText("Ejemplo").textContent).toContain("-ELE-");
  });

  it("says what is wrong with the template and goes back to the standard on request", () => {
    render(<Harness start={{ ...DEFAULTS, template: "{task}-{nope}" }} />);
    expect(screen.getByText(/unknown: \{nope\}/)).toBeTruthy();
    expect(screen.getByLabelText("Ejemplo").textContent).toBe("—");
    fireEvent.click(screen.getByText("Usar la nomenclatura estándar"));
    expect(screen.getByLabelText("state").textContent).toBe("standard");
  });

  it("shows the errors the server gave", () => {
    render(<Harness start={{ ...DEFAULTS }} errors={{ "naming.number_digits": "between 1 and 6" }} />);
    expect(screen.getByText("between 1 and 6")).toBeTruthy();
  });
});
