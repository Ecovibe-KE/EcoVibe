/**
 * The results endpoint stores the persisted breakdown; a few presentation
 * fields live on the assessment record. Merge them into the same shape used
 * by the preview endpoint before handing data to the dashboard component.
 */
export const normalizeStoredResults = (
  assessment = {},
  results = {},
  recommendations = [],
) => {
  const activities = results.activities || assessment.activities || [];
  return {
    ...results,
    assessment_type: results.assessment_type || assessment.assessment_type,
    subject_name: results.subject_name || assessment.subject_name,
    country: results.country || assessment.country,
    period_label:
      results.period_label || assessment.reporting_period || "Not specified",
    totals: results.totals || {
      kg_co2e: assessment.total_kg_co2e,
      tonnes_co2e: assessment.total_tonnes_co2e,
    },
    methodology: results.methodology || {
      methodology_version: assessment.methodology_version,
      engine_version: assessment.engine_version,
      formula: "Emissions (kg CO2e) = activity data x emission factor",
      disclosure:
        "Calculated estimate using administrator-approved factors. " +
        "This is not an independently verified emissions inventory.",
    },
    activities,
    warnings:
      results.warnings ||
      activities.filter((item) => item.error).map((item) => item.error),
    recommendations: recommendations || results.recommendations || [],
  };
};
