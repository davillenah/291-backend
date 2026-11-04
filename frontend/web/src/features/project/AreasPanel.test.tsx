import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AreasPanel, { areaOf } from "./AreasPanel";

const t = (k: string) => k;

describe("AreasPanel", () => {
  const rooms = [
    { id: "r1", name: "DORM. 1", code: "PT-01", written_m2: 10.5, area_m2: 16.99 },
    { id: "r2", name: "", area_m2: 9.28 },
  ];

  it("takes the area written on the plan over the measured one", () => {
    expect(areaOf(rooms[0])).toBe(10.5);
    expect(areaOf(rooms[1])).toBe(9.28);
  });

  it("lists every room with its code and name, and the total", () => {
    render(<AreasPanel rooms={rooms} tl={t} />);
    const table = screen.getByRole("table");
    expect(within(table).getByText("PT-01")).toBeTruthy();
    expect(within(table).getByText("DORM. 1")).toBeTruthy();
    expect(within(table).getByText("A2")).toBeTruthy();               // a room with no code is numbered
    expect(within(table).getByText(/9,28 ≈/)).toBeTruthy();           // the measured one is marked as approximate
    expect(within(table).getByText(/19,78/)).toBeTruthy();            // 10,50 + 9,28
  });

  it("says so when there are no rooms", () => {
    render(<AreasPanel rooms={[]} tl={t} />);
    expect(screen.getByText("plan.areas.none")).toBeTruthy();
  });
});
