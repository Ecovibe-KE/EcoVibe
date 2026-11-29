import { jsPDF } from "jspdf";
import autoTable from "jspdf-autotable";

const number = (value, digits = 2) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed.toFixed(digits) : "0.00";
};

/**
 * Generate a PDF locally from data already retrieved through the authenticated
 * API. The file never bypasses the server's owner/admin authorisation checks.
 */
export const downloadCarbonPdf = ({ assessment, results, recommendations }) => {
  const doc = new jsPDF();
  const subject =
    assessment?.subject_name || results?.subject_name || "Assessment";
  const period =
    results?.period_label || assessment?.reporting_period || "Not specified";

  doc.setFontSize(18);
  doc.text("EcoVibe Carbon Footprint Report", 14, 22);
  doc.setFontSize(11);
  doc.text(`Subject: ${subject}`, 14, 38);
  doc.text(`Assessment ID: ${assessment?.id ?? "preview"}`, 14, 45);
  doc.text(`Reporting period: ${period}`, 14, 52);
  doc.text(
    `Methodology: ${results?.methodology?.methodology_version || "See API response"}`,
    14,
    59,
  );

  autoTable(doc, {
    startY: 68,
    head: [["Metric", "Value"]],
    body: [
      ["Total kg CO2e", number(results?.totals?.kg_co2e)],
      ["Total tonnes CO2e", number(results?.totals?.tonnes_co2e, 4)],
      ["Status", results?.status || "completed"],
      [
        "Result status detail",
        results?.warnings?.length ? "partial" : "complete",
      ],
    ],
    theme: "grid",
  });

  autoTable(doc, {
    head: [["Category", "kg CO2e"]],
    body: Object.entries(results?.by_category || {}).map(([key, value]) => [
      key,
      number(value),
    ]),
    theme: "grid",
  });

  autoTable(doc, {
    head: [["Activity", "Category", "kg CO2e", "Factor source"]],
    body: (results?.activities || []).map((activity) => [
      activity.activity_type || "-",
      activity.category || "-",
      activity.emissions_kg_co2e === null
        ? "not calculated"
        : number(activity.emissions_kg_co2e),
      activity.factor_snapshot?.source_organization || "-",
    ]),
    theme: "grid",
  });

  autoTable(doc, {
    head: [["Priority", "Recommendation", "Illustrative reduction kg"]],
    body: (recommendations || results?.recommendations || []).map((item) => [
      item.priority ?? "-",
      item.title,
      number(item.estimated_reduction_kg),
    ]),
    theme: "grid",
  });

  const pageHeight = doc.internal.pageSize.height;
  doc.setFontSize(9);
  doc.text(
    "Estimate calculated from administrator-approved factors. Not a verified inventory.",
    14,
    pageHeight - 14,
  );

  const safeName = String(subject)
    .replace(/[^a-z0-9]+/gi, "-")
    .toLowerCase();
  doc.save(`ecovibe-carbon-${safeName || "report"}.pdf`);
};
