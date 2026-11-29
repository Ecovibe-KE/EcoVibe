import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "../../../src/api/axiosConfig";
import * as carbon from "../../../src/api/services/carbon";
import { ENDPOINTS } from "../../../src/api/endpoints";

vi.mock("../../../src/api/axiosConfig");

describe("carbon API service", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("fetches categories and calculation results", async () => {
    const categoryData = { status: "success", data: { categories: [] } };
    api.request.mockResolvedValueOnce({ data: categoryData });
    api.request.mockResolvedValueOnce({ data: { status: "success", data: { totals: {} } } });

    const categories = await carbon.getCarbonCategories();
    const calculation = await carbon.calculateFootprint({ activities: [] });

    expect(api.request).toHaveBeenNthCalledWith(1, {
      method: "get",
      url: ENDPOINTS.carbonCategories,
    });
    expect(api.request).toHaveBeenNthCalledWith(2, {
      method: "post",
      url: ENDPOINTS.carbonCalculate,
      data: { activities: [] },
    });
    expect(categories).toEqual(categoryData);
    expect(calculation.data.totals).toEqual({});
  });

  it("builds filtered assessment and factor query strings", async () => {
    api.request.mockResolvedValue({ data: { status: "success", data: {} } });

    await carbon.listCarbonAssessments({ assessment_type: "business", page: 2 });
    await carbon.listCarbonEmissionFactors({ category: "energy", search: "grid" });

    expect(api.request).toHaveBeenNthCalledWith(1, {
      method: "get",
      url: "/carbon/assessments?assessment_type=business&page=2",
    });
    expect(api.request).toHaveBeenNthCalledWith(2, {
      method: "get",
      url: "/carbon/emission-factors?category=energy&search=grid",
    });
  });

  it("uses the authenticated blob request for CSV reports", async () => {
    const blob = new Blob(["id,value"], { type: "text/csv" });
    api.get.mockResolvedValueOnce({ data: blob });

    const result = await carbon.downloadCarbonReport(7);

    expect(api.get).toHaveBeenCalledWith(ENDPOINTS.carbonAssessmentReport(7), {
      responseType: "blob",
    });
    expect(result).toBe(blob);
  });

  it("normalises API error responses", async () => {
    api.request.mockRejectedValueOnce({ data: { message: "No approved factor found" } });

    await expect(carbon.createCarbonAssessment({})).rejects.toThrow(
      "No approved factor found",
    );
  });

  it("exposes admin approval and deactivation calls", async () => {
    api.request.mockResolvedValue({ data: { status: "success" } });

    await carbon.approveEmissionFactor(3);
    await carbon.deactivateEmissionFactor(3);

    expect(api.request).toHaveBeenNthCalledWith(1, {
      method: "post",
      url: ENDPOINTS.adminCarbonEmissionFactorApprove(3),
    });
    expect(api.request).toHaveBeenNthCalledWith(2, {
      method: "delete",
      url: ENDPOINTS.adminCarbonEmissionFactorById(3),
    });
  });
});
