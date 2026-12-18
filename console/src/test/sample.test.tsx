import { act, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { STATUS_OPEN, down, mockEngine, never, renderApp } from "./mock";

describe("sample data", () => {
  it("says the engine is waking when it is away, and shows the sample shop only when asked", async () => {
    mockEngine({ "api/status": down });
    renderApp("/calls");
    await screen.findByTestId("offline-banner");
    expect(screen.queryByTestId("sample-banner")).toBeNull();
    expect(screen.queryByText("98XXXXXX10")).toBeNull();
    await userEvent.setup().click(screen.getByRole("button", { name: "Tab tak sample dekho" }));
    await screen.findByTestId("sample-banner");
    expect(await screen.findByText("98XXXXXX10")).toBeInTheDocument();
  });

  it("never substitutes sample data when a token exists", async () => {
    localStorage.setItem("haanji.token", "tok");
    mockEngine({ "api/status": down });
    renderApp("/calls");
    await screen.findByTestId("offline-banner");
    expect(screen.getByText("OFFLINE")).toBeInTheDocument();
    expect(screen.queryByTestId("sample-banner")).toBeNull();
    expect(screen.queryByText("98XXXXXX10")).toBeNull();
    expect(screen.queryByText("Sample calls")).toBeNull();
  });

  it("shows a checking state, not sample data, while the status call is pending", async () => {
    mockEngine({ "api/status": never });
    renderApp("/calls");
    expect(await screen.findByText(/Engine check ho raha hai/)).toBeInTheDocument();
    expect(screen.queryByTestId("sample-banner")).toBeNull();
    expect(screen.queryByText("98XXXXXX10")).toBeNull();
  });

  it("shows the shape of the coming page while the free server wakes, and how long it has been", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      mockEngine({ "api/status": never });
      const { container } = renderApp("/dashboard");
      await screen.findByText(/Engine check ho raha hai/);
      expect(container.querySelectorAll(".sk-tile").length).toBe(6);
      expect(screen.queryByText(/^\d+ sec$/)).toBeNull();
      // a slow CI runner once missed the first tick: step the clock and give the find room
      for (let i = 0; i < 4; i++) act(() => { vi.advanceTimersByTime(2000); });
      expect(await screen.findByText(/^\d+ sec$/, {}, { timeout: 5000 })).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows the made-up shop on the Sample switch even with the engine up, and the real calls when it is off", async () => {
    localStorage.setItem("haanji.sample", "1");
    mockEngine({ "api/status": () => STATUS_OPEN, "api/conversations": () => ({ conversations: [] }) });
    renderApp("/customers");
    expect(await screen.findByText(/100 nakli customers/)).toBeInTheDocument();
    expect(await screen.findByText("100 customers")).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "Asli data dikhao" }));
    expect(screen.queryByText(/100 nakli customers/)).toBeNull();
    expect(localStorage.getItem("haanji.sample")).toBeNull();
  });
});
