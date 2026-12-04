import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CarbonResultsView from "../../../src/components/carbon/CarbonResultsView";
import { downloadCarbonPdf } from "../../../src/utils/carbonReport";

vi.mock("recharts", () => {
  const passthrough = ({ children }) => <div>{children}</div>;
  return {
    Bar: passthrough,
    BarChart: passthrough,
    CartesianGrid: passthrough,
    Cell: passthrough,
    Legend: passthrough,
    Pie: passthrough,
    PieChart: passthrough,
    ResponsiveContainer: passthrough,
    Tooltip: passthrough,
    XAxis: passthrough,
    YAxis: passthrough,
  };
});

vi.mock("../../../src/utils/carbonReport", () => ({
  downloadCarbonPdf: vi.fn(),
}));

const results = {
  status: "partial",
  period_label: "Q1 2026",
  totals: { kg_co2e: 42, tonnes_co2e: 0.042 },
  by_category: { energy: 42 },
  by_scope: { scope2: 42 },
  by_gas: { CO2e: 42 },
  hotspots: [{ category: "energy", kg_co2e: 42, percentage: 100 }],
  waste_metrics: {
    total_waste_tonnes: 1,
    total_diverted_tonnes: 0.5,
    recycling_rate_percent: 50,
    waste_recovery_rate_percent: 50,
    note: "Reported mass included even where no factor was applied.",
  },
  activities: [
    {
      id: 1,
      activity_type: "electricity",
      category: "energy",
      quantity: 100,
      unit: "kWh",
      scope: "scope2",
      emissions_kg_co2e: 42,
      factor_snapshot: {
        source_organization: "DEFRA",
        emission_value: 0.42,
        unit: "kWh",
        publication_year: 2024,
        geographic_applicability: "United Kingdom",
      },
    },
  ],
  warnings: ["transport/bus_matatu: No approved factor found"],
  recommendations: [
    {
      priority: 1,
      category: "energy",
      title: "Improve efficiency",
      description: "Review purchased electricity use",
      estimated_reduction_kg: 5,
    },
  ],
  methodology: {
    engine_version: "1.0.0",
    methodology_version: "EcoVibe GHG Protocol v1.0",
    formula: "Emissions (kg CO2e) = activity data x emission factor",
    disclosure:
      "Calculated estimate using administrator-approved factors. This is not an independently verified emissions inventory.",
  },
};

describe("CarbonResultsView", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows totals, warnings, recommendations and factor provenance", () => {
    render(<CarbonResultsView results={results} />);

    expect(screen.getByText("0.0420 t")).toBeInTheDocument();
    expect(screen.getByText("42.00 kg")).toBeInTheDocument();
    expect(
      screen.getByText(/some activities could not be calculated/i),
    ).toBeInTheDocument();
    expect(screen.getByText("Improve efficiency")).toBeInTheDocument();
    expect(
      screen.getAllByText((_, element) =>
        Boolean(element?.textContent?.includes("DEFRA")),
      ).length,
    ).toBeGreaterThan(0);
    expect(screen.getByText(/not an independently verified/i)).toBeInTheDocument();
  });

  it("generates a PDF and supports the authenticated CSV callback", () => {
    const onDownloadCsv = vi.fn();
    render(
      <CarbonResultsView
        results={results}
        assessment={{ id: 3, subject_name: "Office" }}
        recommendations={results.recommendations}
        onDownloadCsv={onDownloadCsv}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /download pdf report/i }));
    expect(downloadCarbonPdf).toHaveBeenCalledWith(
      expect.objectContaining({ assessment: expect.objectContaining({ id: 3 }) }),
    );

    fireEvent.click(screen.getByRole("button", { name: /download csv report/i }));
    expect(onDownloadCsv).toHaveBeenCalled();
  });
});
