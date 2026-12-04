import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import CarbonHistory from "../../../src/components/carbon/CarbonHistory";
import * as carbonApi from "../../../src/api/services/carbon";
import { toast } from "react-toastify";

vi.mock("react-toastify", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

const listResponse = {
  status: "success",
  data: {
    assessments: [
      {
        id: 12,
        subject_name: "Q1 office footprint",
        assessment_type: "business",
        reporting_period: "Q1 2026",
        total_tonnes_co2e: 3.4567,
        status: "completed",
        created_at: "2026-02-01T10:00:00Z",
      },
    ],
    pagination: { page: 1, pages: 1, per_page: 10, total: 1 },
  },
};

describe("CarbonHistory", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(carbonApi, "listCarbonAssessments").mockResolvedValue(listResponse);
    vi.spyOn(carbonApi, "deleteCarbonAssessment").mockResolvedValue({
      status: "success",
    });
  });

  const renderPage = () =>
    render(
      <MemoryRouter>
        <CarbonHistory />
      </MemoryRouter>,
    );

  it("lists saved assessments with a detail link", async () => {
    renderPage();

    expect(await screen.findByText("Q1 office footprint")).toBeInTheDocument();
    expect(screen.getByText("3.4567")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View" })).toHaveAttribute(
      "href",
      "/dashboard/carbon/assessments/12",
    );
  });

  it("passes filters to the list endpoint", async () => {
    renderPage();
    await screen.findByText("Q1 office footprint");

    fireEvent.change(screen.getByLabelText("Filter by assessment type"), {
      target: { value: "personal" },
    });

    await waitFor(() => {
      expect(carbonApi.listCarbonAssessments).toHaveBeenLastCalledWith(
        expect.objectContaining({ assessment_type: "personal", page: 1 }),
      );
    });
  });

  it("deletes an assessment after confirmation", async () => {
    const confirmSpy = vi.spyOn(window, "confirm").mockReturnValue(true);
    renderPage();
    await screen.findByText("Q1 office footprint");

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));

    await waitFor(() => {
      expect(carbonApi.deleteCarbonAssessment).toHaveBeenCalledWith(12);
    });
    expect(toast.success).toHaveBeenCalledWith("Assessment deleted");
    confirmSpy.mockRestore();
  });
});
