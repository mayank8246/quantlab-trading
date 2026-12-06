import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Candles, Heatmap } from "@/components/charts/charts";
import { ConfirmDialog } from "@/components/ui/overlay";
import { EmptyState, ErrorState, FreshnessBadge, Stat } from "@/components/ui/primitives";
import { MetricsTable } from "@/components/metrics";
import { loginSchema, registerSchema } from "@/components/auth-form";

describe("ui primitives", () => {
  it("labels demo data honestly", () => {
    render(<FreshnessBadge value="demo" />);
    expect(screen.getByText(/demo · simulated/i)).toBeInTheDocument();
  });
  it("renders stat, empty and error states", async () => {
    const retry = vi.fn();
    render(<><Stat label="Sharpe" value="1.20" /><EmptyState title="Nothing here" /><ErrorState error={new Error("Network down")} retry={retry} /></>);
    expect(screen.getByText("Sharpe")).toBeInTheDocument();
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Network down");
    await userEvent.click(screen.getByRole("button", { name: /try again/i }));
    expect(retry).toHaveBeenCalled();
  });
});

describe("ConfirmDialog", () => {
  it("is hidden when closed and wires confirm/cancel/Escape", async () => {
    const onConfirm = vi.fn(), onCancel = vi.fn();
    const { rerender } = render(<ConfirmDialog open={false} title="Delete?" text="Sure" onConfirm={onConfirm} onCancel={onCancel} />);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    rerender(<ConfirmDialog open title="Delete?" text="Sure" confirmLabel="Delete" onConfirm={onConfirm} onCancel={onCancel} />);
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(onConfirm).toHaveBeenCalledOnce();
    await userEvent.keyboard("{Escape}");
    expect(onCancel).toHaveBeenCalled();
  });
});

describe("validation schemas", () => {
  it("rejects weak passwords on register but not on login", () => {
    expect(registerSchema.safeParse({ email: "a@b.co", password: "short1" }).success).toBe(false);
    expect(registerSchema.safeParse({ email: "a@b.co", password: "onlyletterspass" }).success).toBe(false);
    expect(registerSchema.safeParse({ email: "a@b.co", password: "goodpassw0rd1" }).success).toBe(true);
    expect(loginSchema.safeParse({ email: "nope", password: "x" }).success).toBe(false);
  });
});

describe("metrics + charts", () => {
  it("shows n/a for missing metrics and keeps VaR uncoloured", () => {
    render(<MetricsTable columns={[{ title: "S", metrics: { total_return: 0.1, var_95: 0.02, sharpe: null } }]} />);
    expect(screen.getByText("10.00%")).toHaveClass("text-up");
    expect(screen.getByText("2.00%")).not.toHaveClass("text-up");
    expect(screen.queryByText("Sharpe ratio")).toBeNull();
  });
  it("renders the correlation heatmap as an accessible table", () => {
    render(<Heatmap labels={["A", "B"]} matrix={[[1, 0.5], [0.5, 1]]} />);
    expect(screen.getByRole("table", { name: /correlation/i })).toBeInTheDocument();
    expect(screen.getAllByText("0.50")).toHaveLength(2);
  });
  it("mounts the candlestick chart without crashing", () => {
    class RO { observe() {} unobserve() {} disconnect() {} }
    vi.stubGlobal("ResizeObserver", RO);
    render(<Candles bars={[{ date: "2024-01-01", open: 1, high: 2, low: 0.5, close: 1.5, volume: 10, daily_return: null }]} />);
    expect(screen.getByRole("img", { name: /candlestick/i })).toBeInTheDocument();
  });
});
