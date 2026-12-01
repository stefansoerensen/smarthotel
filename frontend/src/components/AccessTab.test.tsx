import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as access from "../services/access";
import AccessTab from "./AccessTab";

const active = {
  id: "k1",
  room_code: "101",
  reservation_code: "R-2041",
  valid_from: "2026-11-12T14:00:00Z",
  valid_until: "2026-11-14T10:00:00Z",
  lock_system: "simulator",
  status: "active" as const,
  revoked_at: null,
};

describe("AccessTab", () => {
  beforeEach(() => {
    vi.spyOn(access, "listAccessKeys").mockResolvedValue({ items: [active], total: 1 });
  });

  it("lists the keys the Hotel OS issued", async () => {
    render(<AccessTab propertyCode="HAM1" />);
    const row = await screen.findByRole("row", { name: /101/ });
    expect(within(row).getByText("R-2041")).toBeInTheDocument();
    expect(within(row).getByText("aktiv")).toBeInTheDocument();
    expect(screen.getByText(/vom Hotel OS/)).toBeInTheDocument();
  });

  it("shows withdrawn keys on request", async () => {
    const spy = vi.spyOn(access, "listAccessKeys");
    render(<AccessTab propertyCode="HAM1" />);
    await screen.findByRole("row", { name: /101/ });
    await userEvent.click(screen.getByLabelText("Entzogene Schlüssel zeigen"));
    expect(spy).toHaveBeenLastCalledWith("HAM1", true);
  });
});
