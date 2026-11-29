import React, { useEffect, useState } from "react";
import { Alert, Badge, Button, Card, Col, Row } from "react-bootstrap";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "react-toastify";
import {
  deleteCarbonAssessment,
  downloadCarbonReport,
  getCarbonAssessment,
  getCarbonRecommendations,
  getCarbonResults,
} from "../../api/services/carbon";
import { normalizeStoredResults } from "../../utils/carbonResults";
import CarbonResultsView from "./CarbonResultsView";
import "../../css/Carbon.css";

const CarbonAssessmentDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [assessment, setAssessment] = useState(null);
  const [results, setResults] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [downloadingCsv, setDownloadingCsv] = useState(false);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      try {
        const [assessmentResponse, resultsResponse, recommendationsResponse] =
          await Promise.all([
            getCarbonAssessment(id),
            getCarbonResults(id),
            getCarbonRecommendations(id),
          ]);
        if (!active) return;
        const currentAssessment = assessmentResponse.data || {};
        const currentResults = resultsResponse.data || {};
        setAssessment(currentAssessment);
        setResults(
          normalizeStoredResults(
            currentAssessment,
            currentResults,
            recommendationsResponse.data || [],
          ),
        );
        setRecommendations(recommendationsResponse.data || []);
        setError("");
      } catch (loadError) {
        if (active)
          setError(loadError.message || "Could not load this assessment");
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [id]);

  const handleCsv = async () => {
    setDownloadingCsv(true);
    try {
      const blob = await downloadCarbonReport(id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `ecovibe-carbon-assessment-${id}.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      toast.success("CSV report downloaded");
    } catch (downloadError) {
      toast.error(downloadError.message || "Could not download the CSV report");
    } finally {
      setDownloadingCsv(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm("Delete this assessment?")) return;
    try {
      await deleteCarbonAssessment(id);
      toast.success("Assessment deleted");
      navigate("/dashboard/carbon/history");
    } catch (deleteError) {
      toast.error(deleteError.message || "Could not delete this assessment");
    }
  };

  if (loading) return <Alert variant="info">Loading assessment…</Alert>;
  if (error) {
    return (
      <div className="carbon-page">
        <Alert variant="danger">{error}</Alert>
        <Link
          className="btn btn-outline-success"
          to="/dashboard/carbon/history"
        >
          Back to history
        </Link>
      </div>
    );
  }

  return (
    <div className="carbon-page">
      <div className="carbon-page-header">
        <div>
          <h2>{assessment?.subject_name || "Carbon assessment"}</h2>
          <p className="text-muted mb-0">
            {assessment?.assessment_type && (
              <Badge bg="outline-secondary" className="text-capitalize me-2">
                {assessment.assessment_type}
              </Badge>
            )}
            {assessment?.country && <span>Country: {assessment.country}</span>}
            {assessment?.organization_name && (
              <span> · {assessment.organization_name}</span>
            )}
          </p>
        </div>
        <div className="carbon-actions">
          <Link
            className="btn btn-outline-success"
            to="/dashboard/carbon/history"
          >
            Back to history
          </Link>
          <Button variant="outline-danger" onClick={handleDelete}>
            Delete
          </Button>
        </div>
      </div>

      <Row className="g-3 mb-3">
        <Col md={3}>
          <Card className="carbon-card">
            <Card.Body>
              <div className="carbon-summary-label">Total CO2e</div>
              <div className="carbon-metric-value">
                {Number(assessment?.total_tonnes_co2e || 0).toFixed(4)} t
              </div>
            </Card.Body>
          </Card>
        </Col>
        <Col md={3}>
          <Card className="carbon-card">
            <Card.Body>
              <div className="carbon-summary-label">Reporting period</div>
              <div>{assessment?.reporting_period || "Not specified"}</div>
            </Card.Body>
          </Card>
        </Col>
        <Col md={3}>
          <Card className="carbon-card">
            <Card.Body>
              <div className="carbon-summary-label">Methodology</div>
              <div className="small">
                {assessment?.methodology_version || "-"}
              </div>
            </Card.Body>
          </Card>
        </Col>
        <Col md={3}>
          <Card className="carbon-card">
            <Card.Body>
              <div className="carbon-summary-label">Created</div>
              <div>
                {assessment?.created_at
                  ? new Date(assessment.created_at).toLocaleString()
                  : "-"}
              </div>
            </Card.Body>
          </Card>
        </Col>
      </Row>

      <CarbonResultsView
        results={results}
        recommendations={recommendations}
        assessment={assessment}
        onDownloadCsv={handleCsv}
        downloadingCsv={downloadingCsv}
      />
    </div>
  );
};

export default CarbonAssessmentDetail;
