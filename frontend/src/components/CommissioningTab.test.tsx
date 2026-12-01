import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as twin from "../services/twin";
import type { Room } from "../types";
import CommissioningTab from "./CommissioningTab";

function point(key: string, label: string, commissioning: "passed" | "failed" | null = null) {
  return {
    key,
    label,
    kind: key,
    unit: null,
    writable: false,
    device_code: `101-${key.toUpperCase()}`,
    value: null,
    value_at: null,
    source: null,
    desired: null,
    desired_at: null,
    commissioning,
    commissioning_note: commissioning === "failed" ? "Kontakt meldet nicht" : null,
    commissioned_at: null,
    commissioned_by: null,
  };
}

const room: Room = {
  code: "101",
  name: "Zimmer 101",
  floor: "1",
  room_type_code: "STD",
  gateway_code: null,
  occupancy: null,
  mode: null,
  reservation_code: null,
  sensed: null,
  presence_seen_at: null,
  status_proposal: null,
  alarms: [],
  points: [point("temperature", "Raumtemperatur", "passed"), point("window", "Fenster", "failed"), point("presence", "Präsenz")],
};

describe("CommissioningTab", () => {
  beforeEach(() => {
    vi.spyOn(twin, "listRooms").mockResolvedValue({ items: [room], total: 1 });
    vi.spyOn(twin, "getCommissioning").mockResolvedValue({
      total: 3,
      passed: 1,
      failed: 1,
      open: 1,
      rooms: [{ room_code: "101", total: 3, passed: 1, failed: 1, open: 1 }],
    });
  });

  it("shows progress and the state of each point", async () => {
    render(<CommissioningTab propertyCode="HAM1" />);
    const figures = await screen.findByRole("list", { name: "Inbetriebnahme" });
    expect(within(figures).getByText("1 von 3 bestanden")).toBeInTheDocument();
    expect(within(figures).getByText("1 Fehler")).toBeInTheDocument();
    const failed = screen.getByRole("row", { name: /Fenster/ });
    expect(within(failed).getByText("Fehler: Kontakt meldet nicht")).toBeInTheDocument();
  });

  it("marks an open point as passed", async () => {
    const commission = vi.spyOn(twin, "commissionPoint").mockResolvedValue(room);
    render(<CommissioningTab propertyCode="HAM1" />);
    const open = await screen.findByRole("row", { name: /Präsenz/ });
    await userEvent.click(within(open).getByRole("button", { name: "OK" }));
    expect(commission).toHaveBeenCalledWith("HAM1", "101", "presence", { result: "passed" });
  });

  it("records a failure with a note", async () => {
    const commission = vi.spyOn(twin, "commissionPoint").mockResolvedValue(room);
    render(<CommissioningTab propertyCode="HAM1" />);
    const open = await screen.findByRole("row", { name: /Präsenz/ });
    await userEvent.type(within(open).getByRole("textbox", { name: "Notiz Präsenz" }), "kein Signal");
    await userEvent.click(within(open).getByRole("button", { name: "Fehler" }));
    expect(commission).toHaveBeenCalledWith("HAM1", "101", "presence", { result: "failed", note: "kein Signal" });
  });
});
