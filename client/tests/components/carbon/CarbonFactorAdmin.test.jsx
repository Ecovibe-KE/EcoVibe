import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import CarbonFactorAdmin from "../../../src/components/carbon/CarbonFactorAdmin";
import * as carbonApi from "../../../src/api/services/carbon";
import { toast } from "react-toastify";

vi.mock("react-toastify", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

const factor = {
  id: 1,
  name: "Grid electricity (documented example)",
  category: "energy",
  activity_type: "electricity",
  emission_value: 0.04927,
  unit: "MWh",
  source_organization: "EPRA",
  source_reference: "Bi-Annual Energy Report",
  publication_year: 2025,
  geographic_applicability: "Kenya, generation-based",
  approval_status: "pending",
  is_active: true,
};

describe("CarbonFactorAdmin", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(carbonApi, "getAdminEmissionFactors").mockResolvedValue({
      status: "success",
      data: [factor],
    });
    vi.spyOn(carbonApi, "getCarbonCategories").mockResolvedValue({
      status: "success",
      data: {
        categories: [
          { key: "energy", label: "Energy consumption", activity_types: ["electricity"] },
        ],
      },
    });
    vi.spyOn(carbonApi, "createEmissionFactor").mockResolvedValue({
      status: "success",
      data: factor,
    });
    vi.spyOn(carbonApi, "approveEmissionFactor").mockResolvedValue({
      status: "success",
      data: { ...factor, approval_status: "approved" },
    });
  });

  const renderPage = () =>
    render(
      <MemoryRouter>
        <CarbonFactorAdmin />
      </MemoryRouter>,
    );

  it("lists documented factors with provenance and approval status", async () => {
    renderPage();

    expect(await screen.findByText(factor.name)).toBeInTheDocument();
    expect(screen.getByText(/bi-annual energy report/i)).toBeInTheDocument();
    expect(screen.getByText("pending")).toBeInTheDocument();
  });

  it("submits a new factor as pending with mandatory provenance", async () => {
    renderPage();
    await screen.findByText(factor.name);
    fireEvent.click(screen.getByRole("button", { name: "Add factor" }));

    const fields = {
      "Factor name": "Documented diesel factor",
      "Factor activity type": "diesel",
      "Factor emission value": "2.68",
      "Factor unit": "litre",
      "Factor geographic applicability": "United Kingdom",
      "Factor source organisation": "DEFRA",
      "Factor source reference": "GHG conversion factors 2024",
      "Factor publication year": "2024",
    };
    Object.entries(fields).forEach(([label, value]) => {
      fireEvent.change(screen.getByLabelText(label), { target: { value } });
    });
    fireEvent.click(screen.getByRole("button", { name: /submit for approval/i }));

    await waitFor(() => {
      expect(carbonApi.createEmissionFactor).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "Documented diesel factor",
          emission_value: 2.68,
          publication_year: 2024,
          source_organization: "DEFRA",
          approval_status: "pending",
        }),
      );
    });
    expect(toast.success).toHaveBeenCalledWith("Factor submitted for approval");
  });

  it("approves a pending factor", async () => {
    renderPage();
    await screen.findByText(factor.name);

    fireEvent.click(screen.getByRole("button", { name: "Approve" }));

    await waitFor(() => {
      expect(carbonApi.approveEmissionFactor).toHaveBeenCalledWith(1);
    });
    expect(toast.success).toHaveBeenCalledWith("Factor approved");
  });
});
