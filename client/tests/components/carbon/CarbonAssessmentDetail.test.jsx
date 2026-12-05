import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import CarbonAssessmentDetail from "../../../src/components/carbon/CarbonAssessmentDetail";
import * as carbonApi from "../../../src/api/services/carbon";
import { toast } from "react-toastify";

const mockedNavigate = vi.fn();

vi.mock("react-router-dom", async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    useNavigate: () => mockedNavigate,
    useParams: () => ({ id: "12" }),
  };
});

vi.mock("react-toastify", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

vi.mock("../../../src/components/carbon/CarbonResultsView", () => ({
  default: ({ results, recommendations, onDownloadCsv }) => (
    <div data-testid="results-view">
      <span data-testid="total">{results.totals?.kg_co2e}</span>
      <span data-testid="recommendations">{recommendations.length}</span>
      <span data-testid="warnings">{results.warnings?.length}</span>
      <button onClick={onDownloadCsv}>Download CSV report</button>
    </div>
  ),
}));

describe("CarbonAssessmentDetail", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    vi.spyOn(carbonApi, "getCarbonAssessment").mockResolvedValue({
      status: "success",
      data: {
        id: 12,
        subject_name: "Office footprint",
        assessment_type: "business",
        country: "KE",
        reporting_period: "Q1 2026",
        methodology_version: "EcoVibe GHG Protocol v1.0",
        total_kg_co2e: 3456.7,
        total_tonnes_co2e: 3.4567,
        created_at: "2026-02-01T10:00:00Z",
        activities: [
          {
            id: 1,
            category: "energy",
            activity_type: "electricity",
            emissions_kg_co2e: 3456.7,
            error: null,
          },
        ],
      },
    });
    vi.spyOn(carbonApi, "getCarbonResults").mockResolvedValue({
      status: "success",
      data: {
        status: "completed",
        period_label: "Q1 2026",
        by_category: { energy: 3456.7 },
        by_scope: { scope2: 3456.7 },
      },
    });
    vi.spyOn(carbonApi, "getCarbonRecommendations").mockResolvedValue({
      status: "success",
      data: [
        {
          priority: 1,
          category: "energy",
          title: "Switch tariff",
          description: "Use a lower-carbon supplier",
          estimated_reduction_kg: 500,
        },
      ],
    });
    vi.spyOn(carbonApi, "downloadCarbonReport").mockResolvedValue(
      new Blob(["id,value"], { type: "text/csv" }),
    );
  });

  const renderPage = () =>
    render(
      <MemoryRouter>
        <CarbonAssessmentDetail />
      </MemoryRouter>,
    );

  it("merges stored results, assessment metadata and recommendations", async () => {
    renderPage();

    expect(await screen.findByText("Office footprint")).toBeInTheDocument();
    expect(screen.getByTestId("total")).toHaveTextContent("3456.7");
    expect(screen.getByTestId("recommendations")).toHaveTextContent("1");
    expect(screen.getByTestId("warnings")).toHaveTextContent("0");
    expect(carbonApi.getCarbonAssessment).toHaveBeenCalledWith("12");
    expect(carbonApi.getCarbonResults).toHaveBeenCalledWith("12");
    expect(carbonApi.getCarbonRecommendations).toHaveBeenCalledWith("12");
  });

  it("downloads the authenticated CSV report", async () => {
    const createObjectURL = vi.fn(() => "blob:carbon");
    const revokeObjectURL = vi.fn();
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: createObjectURL,
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      value: revokeObjectURL,
    });

    renderPage();
    fireEvent.click(await screen.findByRole("button", { name: /download csv report/i }));

    await waitFor(() => {
      expect(carbonApi.downloadCarbonReport).toHaveBeenCalledWith("12");
    });
    expect(createObjectURL).toHaveBeenCalled();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:carbon");
    expect(toast.success).toHaveBeenCalledWith("CSV report downloaded");
  });
});
