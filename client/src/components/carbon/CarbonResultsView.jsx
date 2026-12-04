import React from "react";
import { Alert, Badge, Button, Card, Col, Row, Table } from "react-bootstrap";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "react-toastify";
import { downloadCarbonPdf } from "../../utils/carbonReport";
import "../../css/Carbon.css";

const CHART_COLORS = [
  "#2e7d32",
  "#0288d1",
  "#f9a825",
  "#8e24aa",
  "#00897b",
  "#d84315",
];

const fmt = (value, digits = 2) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed.toFixed(digits) : "0.00";
};

const entriesToData = (record = {}) =>
  Object.entries(record).map(([name, value]) => ({
    name,
    value: Number(value) || 0,
  }));

const CarbonResultsView = ({
  results,
  recommendations = [],
  assessment,
  onDownloadCsv,
  downloadingCsv = false,
}) => {
  if (!results) return null;

  const categoryData = entriesToData(results.by_category);
  const scopeData = entriesToData(results.by_scope);
  const hotspots = results.hotspots || [];
  const warnings = results.warnings || [];
  const waste = results.waste_metrics || {};
  const activities = results.activities || [];
  const recs = recommendations.length
    ? recommendations
    : results.recommendations || [];

  const handlePdf = () => {
    try {
      downloadCarbonPdf({ assessment, results, recommendations: recs });
      toast.success("PDF report generated");
    } catch (error) {
      console.error(error);
      toast.error("Could not generate the PDF report");
    }
  };

  return (
    <div className="carbon-results">
      <Row className="g-3">
        <Col md={4}>
          <Card className="carbon-summary-card">
            <Card.Body>
              <div className="carbon-summary-label">Total footprint</div>
              <div className="carbon-summary-value">
                {fmt(results.totals?.tonnes_co2e, 4)} t
              </div>
              <div className="carbon-summary-sub">CO2e</div>
            </Card.Body>
          </Card>
        </Col>
        <Col md={4}>
          <Card className="carbon-summary-card">
            <Card.Body>
              <div className="carbon-summary-label">Equivalent</div>
              <div className="carbon-summary-value">
                {fmt(results.totals?.kg_co2e)} kg
              </div>
              <div className="carbon-summary-sub">CO2e total</div>
            </Card.Body>
          </Card>
        </Col>
        <Col md={4}>
          <Card className="carbon-summary-card">
            <Card.Body>
              <div className="carbon-summary-label">Result status</div>
              <div className="mt-2">
                <Badge
                  bg={results.status === "completed" ? "success" : "warning"}
                  className="carbon-status-badge"
                >
                  {results.status}
                </Badge>
              </div>
              <div className="carbon-summary-sub mt-2">
                {results.period_label ||
                  assessment?.reporting_period ||
                  "Not specified"}
              </div>
            </Card.Body>
          </Card>
        </Col>
      </Row>

      {warnings.length > 0 && (
        <Alert variant="warning" className="carbon-warning mt-3">
          <Alert.Heading>Some activities could not be calculated</Alert.Heading>
          <ul className="mb-0">
            {warnings.map((warning, index) => (
              <li key={`${warning}-${index}`}>{warning}</li>
            ))}
          </ul>
          <div className="mt-2 small">
            No factor was invented for these activities. Add a documented factor
            or supply activity data in a supported unit.
          </div>
        </Alert>
      )}

      <Row className="g-3 mt-1">
        <Col lg={6}>
          <Card className="carbon-card h-100">
            <Card.Body>
              <Card.Title>Emissions by category</Card.Title>
              {categoryData.length ? (
                <div className="carbon-chart">
                  <ResponsiveContainer width="100%" height={280}>
                    <PieChart>
                      <Pie
                        data={categoryData}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        innerRadius={60}
                        outerRadius={95}
                        paddingAngle={2}
                        label
                      >
                        {categoryData.map((entry, index) => (
                          <Cell
                            key={entry.name}
                            fill={CHART_COLORS[index % CHART_COLORS.length]}
                          />
                        ))}
                      </Pie>
                      <Tooltip formatter={(value) => `${fmt(value)} kg`} />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-muted mb-0">No calculated categories.</p>
              )}
            </Card.Body>
          </Card>
        </Col>
        <Col lg={6}>
          <Card className="carbon-card h-100">
            <Card.Body>
              <Card.Title>GHG Protocol scopes</Card.Title>
              {scopeData.length ? (
                <div className="carbon-chart">
                  <ResponsiveContainer width="100%" height={280}>
                    <BarChart data={scopeData}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="name" />
                      <YAxis />
                      <Tooltip formatter={(value) => `${fmt(value)} kg`} />
                      <Bar dataKey="value" fill="#2e7d32" name="kg CO2e" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-muted mb-0">
                  Scopes are reported for business and organisational
                  assessments.
                </p>
              )}
            </Card.Body>
          </Card>
        </Col>
      </Row>

      <Row className="g-3 mt-1">
        <Col lg={7}>
          <Card className="carbon-card h-100">
            <Card.Body>
              <Card.Title>Hotspots</Card.Title>
              {hotspots.length ? (
                <Table responsive size="sm" className="carbon-table mb-0">
                  <thead>
                    <tr>
                      <th>Category</th>
                      <th>kg CO2e</th>
                      <th>Share</th>
                    </tr>
                  </thead>
                  <tbody>
                    {hotspots.map((item) => (
                      <tr key={item.category}>
                        <td className="text-capitalize">{item.category}</td>
                        <td>{fmt(item.kg_co2e)}</td>
                        <td>
                          <div className="d-flex align-items-center gap-2">
                            <div className="carbon-progress">
                              <div
                                style={{
                                  width: `${Math.min(item.percentage, 100)}%`,
                                }}
                              />
                            </div>
                            <span>{fmt(item.percentage, 1)}%</span>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
              ) : (
                <p className="text-muted mb-0">No calculated hotspots.</p>
              )}
            </Card.Body>
          </Card>
        </Col>
        <Col lg={5}>
          <Card className="carbon-card h-100">
            <Card.Body>
              <Card.Title>Waste & circularity</Card.Title>
              <Row className="g-2">
                <Col xs={6}>
                  <div className="carbon-metric-label">Total waste</div>
                  <div className="carbon-metric-value">
                    {fmt(waste.total_waste_tonnes)} t
                  </div>
                </Col>
                <Col xs={6}>
                  <div className="carbon-metric-label">Diverted</div>
                  <div className="carbon-metric-value">
                    {fmt(waste.total_diverted_tonnes)} t
                  </div>
                </Col>
                <Col xs={6}>
                  <div className="carbon-metric-label">Recycling rate</div>
                  <div className="carbon-metric-value">
                    {fmt(waste.recycling_rate_percent, 1)}%
                  </div>
                </Col>
                <Col xs={6}>
                  <div className="carbon-metric-label">Recovery rate</div>
                  <div className="carbon-metric-value">
                    {fmt(waste.waste_recovery_rate_percent, 1)}%
                  </div>
                </Col>
              </Row>
              <p className="carbon-footnote mt-3 mb-0">{waste.note}</p>
            </Card.Body>
          </Card>
        </Col>
      </Row>

      <Card className="carbon-card mt-3">
        <Card.Body>
          <Card.Title>Recommended actions</Card.Title>
          {recs.length ? (
            <div className="carbon-recommendations">
              {recs.map((item) => (
                <div
                  className="carbon-recommendation"
                  key={`${item.category}-${item.title}`}
                >
                  <Badge bg="outline-secondary" className="me-2">
                    {item.priority ?? "-"}
                  </Badge>
                  <div>
                    <strong>{item.title}</strong>
                    <p className="mb-1">{item.description}</p>
                    <small className="text-muted">
                      Illustrative reduction: {fmt(item.estimated_reduction_kg)}{" "}
                      kg CO2e
                    </small>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-muted mb-0">
              No category reached the threshold for a recommendation.
            </p>
          )}
        </Card.Body>
      </Card>

      <Card className="carbon-card mt-3">
        <Card.Body>
          <Card.Title>Activity detail & factor provenance</Card.Title>
          <Table responsive size="sm" className="carbon-table">
            <thead>
              <tr>
                <th>Activity</th>
                <th>Data</th>
                <th>Scope</th>
                <th>kg CO2e</th>
                <th>Factor source</th>
              </tr>
            </thead>
            <tbody>
              {activities.map((activity, index) => (
                <tr key={activity.id || index}>
                  <td>
                    <div className="text-capitalize">
                      {activity.activity_type}
                    </div>
                    <small className="text-muted">{activity.category}</small>
                  </td>
                  <td>
                    {activity.emissions_kg_co2e === null
                      ? "Not calculated"
                      : `${fmt(activity.quantity)} ${activity.unit}`}
                  </td>
                  <td>{activity.scope || "-"}</td>
                  <td>
                    {activity.emissions_kg_co2e === null
                      ? "-"
                      : fmt(activity.emissions_kg_co2e)}
                  </td>
                  <td>
                    {activity.factor_snapshot ? (
                      <small>
                        {activity.factor_snapshot.source_organization}
                        <br />
                        {activity.factor_snapshot.emission_value}{" "}
                        {activity.factor_snapshot.unit} CO2e ·{" "}
                        {activity.factor_snapshot.publication_year}
                        <br />
                        <span className="text-muted">
                          {activity.factor_snapshot.geographic_applicability}
                        </span>
                      </small>
                    ) : (
                      <span className="text-muted">No factor applied</span>
                    )}
                    {activity.calculation_note && (
                      <div className="carbon-footnote">
                        {activity.calculation_note}
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Card.Body>
      </Card>

      <Card className="carbon-card mt-3">
        <Card.Body>
          <Card.Title>Methodology & disclosure</Card.Title>
          <p className="mb-1">
            <strong>Formula:</strong> {results.methodology?.formula}
          </p>
          <p className="mb-1">
            <strong>Engine:</strong> {results.methodology?.engine_version} ·{" "}
            {results.methodology?.methodology_version}
          </p>
          <p className="carbon-footnote mb-0">
            {results.methodology?.disclosure}
          </p>
        </Card.Body>
      </Card>

      <div className="carbon-actions mt-3">
        {onDownloadCsv && (
          <Button
            variant="outline-success"
            onClick={onDownloadCsv}
            disabled={downloadingCsv}
          >
            {downloadingCsv ? "Preparing CSV…" : "Download CSV report"}
          </Button>
        )}
        <Button variant="success" onClick={handlePdf}>
          Download PDF report
        </Button>
      </div>
    </div>
  );
};

export default CarbonResultsView;
