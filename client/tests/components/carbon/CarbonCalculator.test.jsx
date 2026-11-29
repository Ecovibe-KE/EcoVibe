import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import CarbonCalculator from "../../../src/components/carbon/CarbonCalculator";
import * as carbonApi from "../../../src/api/services/carbon";
import { toast } from "react-toastify";

const mockedNavigate = vi.fn();

vi.mock("react-router-dom", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, useNavigate: () => mockedNavigate };
});

vi.mock("react-toastify", () => ({
  toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() },
}));

vi.mock("../../../src/components/carbon/CarbonResultsView", () => ({
  default: ({ results }) => (
    <div data-testid="results-dashboard">{results.totals?.kg_co2e ?? "no total"}</div>
  ),
}));

describe("CarbonCalculator", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(carbonApi, "getCarbonCategories").mockResolvedValue({
      status: "success",
      data: {
        categories: [
          { key: "energy", label: "Energy consumption", activity_types: ["electricity"] },
          { key: "waste", label: "Waste management", activity_types: ["organic", "plastic"] },
        ],
        assessment_types: ["personal", "business", "organizational"],
        waste_methods: ["landfill", "recycling", "composting"],
      },
    });
    vi.spyOn(carbonApi, "listCarbonEmissionFactors").mockResolvedValue({
      status: "success",
      data: {
        emission_factors: [
          { id: 1, category: "energy", activity_type: "electricity", unit: "kWh" },
        ],
      },
    });
    vi.spyOn(carbonApi, "calculateFootprint").mockResolvedValue({
      status: "success",
      data: {
        totals: { kg_co2e: 42, tonnes_co2e: 0.042 },
        recommendations: [],
      },
    });
    vi.spyOn(carbonApi, "createCarbonAssessment").mockResolvedValue({
      status: "success",
      data: { assessment: { id: 9 } },
    });
  });

  const renderPage = () =>
    render(
      <MemoryRouter>
        <CarbonCalculator />
      </MemoryRouter>,
    );

  it("previews a calculation using categories and units loaded from the API", async () => {
    renderPage();

    await waitFor(() => {
      expect(screen.getByLabelText("Category 1").options).toHaveLength(2);
    });

    fireEvent.change(screen.getByLabelText("Quantity 1"), { target: { value: "100" } });
    fireEvent.click(screen.getByRole("button", { name: /preview without saving/i }));

    expect(await screen.findByTestId("results-dashboard")).toHaveTextContent("42");
    expect(carbonApi.calculateFootprint).toHaveBeenCalledWith(
      expect.objectContaining({
        assessment_type: "personal",
        country: "KE",
        activities: [
          expect.objectContaining({
            category: "energy",
            activity_type: "electricity",
            quantity: 100,
            unit: "kWh",
          }),
        ],
      }),
    );
    expect(carbonApi.createCarbonAssessment).not.toHaveBeenCalled();
  });

  it("saves a named assessment and opens its detail page", async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByLabelText("Category 1").options).toHaveLength(2);
    });

    fireEvent.change(screen.getByLabelText("Subject name"), {
      target: { value: "Main office" },
    });
    fireEvent.change(screen.getByLabelText("Quantity 1"), { target: { value: "250" } });
    fireEvent.click(screen.getByRole("button", { name: /calculate & save assessment/i }));

    await waitFor(() => {
      expect(mockedNavigate).toHaveBeenCalledWith("/dashboard/carbon/assessments/9");
    });
    expect(carbonApi.createCarbonAssessment).toHaveBeenCalledWith(
      expect.objectContaining({ subject_name: "Main office" }),
    );
    expect(toast.success).toHaveBeenCalledWith("Assessment saved");
  });

  it("requires a subject name when saving and shows category-specific waste fields", async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByLabelText("Category 1").options).toHaveLength(2);
    });

    fireEvent.change(screen.getByLabelText("Quantity 1"), { target: { value: "5" } });
    fireEvent.click(screen.getByRole("button", { name: /calculate & save assessment/i }));
    expect(
      await screen.findByText(/enter a subject name before saving/i),
    ).toBeInTheDocument();
    expect(carbonApi.createCarbonAssessment).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Category 1"), { target: { value: "waste" } });
    expect(screen.getByLabelText("Waste method 1")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Waste method 1"), {
      target: { value: "recycling" },
    });
    fireEvent.change(screen.getByLabelText("Unit 1"), { target: { value: "kg" } });
    fireEvent.click(screen.getByRole("button", { name: /preview without saving/i }));

    await waitFor(() => {
      expect(carbonApi.calculateFootprint).toHaveBeenCalledWith(
        expect.objectContaining({
          activities: [
            expect.objectContaining({ category: "waste", waste_method: "recycling" }),
          ],
        }),
      );
    });
  });
});
