import React, { useEffect, useState } from "react";
import { Alert, Button, Card, Col, Form, Row, Table } from "react-bootstrap";
import { Link } from "react-router-dom";
import { toast } from "react-toastify";
import {
  deleteCarbonAssessment,
  listCarbonAssessments,
} from "../../api/services/carbon";
import "../../css/Carbon.css";

const fmt = (value, digits = 2) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed.toFixed(digits) : "0.00";
};

const CarbonHistory = () => {
  const [filters, setFilters] = useState({
    assessment_type: "",
    status: "",
    search: "",
    page: 1,
  });
  const [data, setData] = useState({ assessments: [], pagination: {} });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      try {
        const response = await listCarbonAssessments(filters);
        if (active) {
          setData(response.data || { assessments: [], pagination: {} });
          setError("");
        }
      } catch (loadError) {
        if (active)
          setError(loadError.message || "Could not load assessment history");
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [filters, refreshKey]);

  const setFilter = (field, value) =>
    setFilters((previous) => ({ ...previous, [field]: value, page: 1 }));

  const handleDelete = async (assessment) => {
    if (!window.confirm(`Delete assessment “${assessment.subject_name}”?`))
      return;
    try {
      await deleteCarbonAssessment(assessment.id);
      toast.success("Assessment deleted");
      setRefreshKey((value) => value + 1);
    } catch (deleteError) {
      toast.error(deleteError.message || "Could not delete this assessment");
    }
  };

  const pagination = data.pagination || {};

  return (
    <div className="carbon-page">
      <div className="carbon-page-header">
        <div>
          <h2>Assessment history</h2>
          <p className="text-muted mb-0">
            Review saved footprints, open detailed results and download reports.
          </p>
        </div>
        <Link className="btn btn-success" to="/dashboard/carbon">
          New assessment
        </Link>
      </div>

      <Card className="carbon-card">
        <Card.Body>
          <div className="carbon-filter-bar">
            <div>
              <Form.Label className="carbon-form-label">Search</Form.Label>
              <Form.Control
                aria-label="Search assessments"
                placeholder="Subject name"
                value={filters.search}
                onChange={(event) => setFilter("search", event.target.value)}
              />
            </div>
            <div>
              <Form.Label className="carbon-form-label">
                Assessment type
              </Form.Label>
              <Form.Select
                aria-label="Filter by assessment type"
                value={filters.assessment_type}
                onChange={(event) =>
                  setFilter("assessment_type", event.target.value)
                }
              >
                <option value="">All types</option>
                <option value="personal">Personal</option>
                <option value="business">Business</option>
                <option value="organizational">Organizational</option>
              </Form.Select>
            </div>
            <div>
              <Form.Label className="carbon-form-label">Status</Form.Label>
              <Form.Select
                aria-label="Filter by status"
                value={filters.status}
                onChange={(event) => setFilter("status", event.target.value)}
              >
                <option value="">All statuses</option>
                <option value="completed">Completed</option>
                <option value="partial">Partial</option>
              </Form.Select>
            </div>
          </div>

          {error && <Alert variant="danger">{error}</Alert>}
          {loading ? (
            <Alert variant="info">Loading assessments…</Alert>
          ) : data.assessments.length === 0 ? (
            <div className="carbon-empty">
              No assessments match these filters.
            </div>
          ) : (
            <Table responsive hover className="carbon-table">
              <thead>
                <tr>
                  <th>Subject</th>
                  <th>Type</th>
                  <th>Period</th>
                  <th>Total t CO2e</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {data.assessments.map((assessment) => (
                  <tr key={assessment.id}>
                    <td>{assessment.subject_name}</td>
                    <td className="text-capitalize">
                      {assessment.assessment_type}
                    </td>
                    <td>{assessment.reporting_period || "Not specified"}</td>
                    <td>{fmt(assessment.total_tonnes_co2e, 4)}</td>
                    <td>
                      <span
                        className={`badge ${
                          assessment.status === "completed"
                            ? "bg-success"
                            : "bg-warning text-dark"
                        }`}
                      >
                        {assessment.status}
                      </span>
                    </td>
                    <td>
                      {assessment.created_at
                        ? new Date(assessment.created_at).toLocaleDateString()
                        : "-"}
                    </td>
                    <td>
                      <div className="d-flex gap-2">
                        <Link
                          className="btn btn-sm btn-outline-success"
                          to={`/dashboard/carbon/assessments/${assessment.id}`}
                        >
                          View
                        </Link>
                        <Button
                          variant="outline-danger"
                          size="sm"
                          onClick={() => handleDelete(assessment)}
                        >
                          Delete
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}

          {pagination.pages > 1 && (
            <Row className="align-items-center mt-3">
              <Col>
                <span className="carbon-hint">
                  Page {pagination.page} of {pagination.pages} ·{" "}
                  {pagination.total} assessments
                </span>
              </Col>
              <Col className="d-flex justify-content-end gap-2">
                <Button
                  variant="outline-secondary"
                  size="sm"
                  disabled={filters.page <= 1}
                  onClick={() =>
                    setFilters((previous) => ({
                      ...previous,
                      page: previous.page - 1,
                    }))
                  }
                >
                  Previous
                </Button>
                <Button
                  variant="outline-secondary"
                  size="sm"
                  disabled={filters.page >= pagination.pages}
                  onClick={() =>
                    setFilters((previous) => ({
                      ...previous,
                      page: previous.page + 1,
                    }))
                  }
                >
                  Next
                </Button>
              </Col>
            </Row>
          )}
        </Card.Body>
      </Card>
    </div>
  );
};

export default CarbonHistory;
