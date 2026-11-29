import React, { useEffect, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  Col,
  Form,
  Row,
  Table,
} from "react-bootstrap";
import { toast } from "react-toastify";
import {
  approveEmissionFactor,
  createEmissionFactor,
  deactivateEmissionFactor,
  getAdminEmissionFactors,
  getCarbonCategories,
} from "../../api/services/carbon";
import "../../css/Carbon.css";

const emptyFactor = () => ({
  name: "",
  category: "energy",
  activity_type: "",
  treatment_method: "",
  emission_value: "",
  unit: "",
  greenhouse_gas: "CO2e",
  co2e_conversion_basis: "kg CO2e per activity unit",
  gwp_version: "AR5",
  geographic_applicability: "",
  country: "",
  source_organization: "",
  source_reference: "",
  publication_year: "",
  effective_date: "",
  expiry_date: "",
  methodology_version: "1.0",
  approval_status: "pending",
  notes: "",
});

const statusClass = (status) => `badge carbon-badge-${status || "pending"}`;

const CarbonFactorAdmin = () => {
  const [factors, setFactors] = useState([]);
  const [categories, setCategories] = useState([]);
  const [form, setForm] = useState(emptyFactor);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadFactors = async () => {
    const response = await getAdminEmissionFactors();
    setFactors(response.data || []);
  };

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const [factorResponse, categoryResponse] = await Promise.all([
          getAdminEmissionFactors(),
          getCarbonCategories(),
        ]);
        if (!active) return;
        setFactors(factorResponse.data || []);
        setCategories(categoryResponse.data?.categories || []);
      } catch (loadError) {
        if (active)
          setError(loadError.message || "Could not load emission factors");
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, []);

  const setField = (field, value) =>
    setForm((previous) => ({ ...previous, [field]: value }));

  const activityTypes = (category) =>
    categories.find((item) => item.key === category)?.activity_types || [];

  const handleSubmit = async (event) => {
    event.preventDefault();
    const required = [
      "name",
      "activity_type",
      "emission_value",
      "unit",
      "co2e_conversion_basis",
      "geographic_applicability",
      "source_organization",
      "source_reference",
      "publication_year",
    ];
    const missing = required.filter(
      (field) => String(form[field] || "").trim() === "",
    );
    if (missing.length) {
      setFormError(`Complete all required fields: ${missing.join(", ")}`);
      return;
    }
    if (
      !Number.isFinite(Number(form.emission_value)) ||
      Number(form.emission_value) < 0
    ) {
      setFormError("Emission value must be a non-negative number");
      return;
    }
    setFormError("");
    setBusy(true);
    try {
      const payload = {
        ...form,
        emission_value: Number(form.emission_value),
        publication_year: Number(form.publication_year),
        approval_status: "pending",
      };
      [
        "treatment_method",
        "gwp_version",
        "country",
        "effective_date",
        "expiry_date",
        "notes",
      ].forEach((field) => {
        if (!String(payload[field] || "").trim()) delete payload[field];
      });
      await createEmissionFactor(payload);
      await loadFactors();
      setForm(emptyFactor());
      setShowForm(false);
      toast.success("Factor submitted for approval");
    } catch (submitError) {
      setFormError(submitError.message || "Could not create this factor");
    } finally {
      setBusy(false);
    }
  };

  const handleApprove = async (factor) => {
    try {
      await approveEmissionFactor(factor.id);
      await loadFactors();
      toast.success("Factor approved");
    } catch (approveError) {
      toast.error(approveError.message || "Could not approve this factor");
    }
  };

  const handleDeactivate = async (factor) => {
    if (!window.confirm(`Deactivate factor “${factor.name}”?`)) return;
    try {
      await deactivateEmissionFactor(factor.id);
      await loadFactors();
      toast.success("Factor deactivated");
    } catch (deactivateError) {
      toast.error(
        deactivateError.message || "Could not deactivate this factor",
      );
    }
  };

  return (
    <div className="carbon-page">
      <div className="carbon-page-header">
        <div>
          <h2>Emission factor catalogue</h2>
          <p className="text-muted mb-0">
            Administer documented factors. New records remain pending until
            approved, and every change is audited by the API.
          </p>
        </div>
        <Button
          variant="success"
          onClick={() => setShowForm((value) => !value)}
        >
          {showForm ? "Cancel" : "Add factor"}
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {showForm && (
        <Form className="carbon-factor-form" onSubmit={handleSubmit}>
          <h5 className="mb-3">New emission factor</h5>
          {formError && <Alert variant="danger">{formError}</Alert>}
          <div className="carbon-factor-form-grid">
            <Form.Group>
              <Form.Label className="carbon-form-label">Name *</Form.Label>
              <Form.Control
                aria-label="Factor name"
                value={form.name}
                onChange={(event) => setField("name", event.target.value)}
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">Category *</Form.Label>
              <Form.Select
                aria-label="Factor category"
                value={form.category}
                onChange={(event) => {
                  setForm((previous) => ({
                    ...previous,
                    category: event.target.value,
                    activity_type: "",
                  }));
                }}
              >
                {categories.map((item) => (
                  <option key={item.key} value={item.key}>
                    {item.label}
                  </option>
                ))}
              </Form.Select>
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Activity type *
              </Form.Label>
              <Form.Control
                list="carbon-factor-activity-types"
                aria-label="Factor activity type"
                value={form.activity_type}
                onChange={(event) =>
                  setField("activity_type", event.target.value)
                }
              />
              <datalist id="carbon-factor-activity-types">
                {activityTypes(form.category).map((type) => (
                  <option key={type} value={type} />
                ))}
              </datalist>
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Treatment method
              </Form.Label>
              <Form.Control
                aria-label="Factor treatment method"
                value={form.treatment_method}
                onChange={(event) =>
                  setField("treatment_method", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Emission value *
              </Form.Label>
              <Form.Control
                type="number"
                min="0"
                step="any"
                aria-label="Factor emission value"
                value={form.emission_value}
                onChange={(event) =>
                  setField("emission_value", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">Unit *</Form.Label>
              <Form.Control
                aria-label="Factor unit"
                value={form.unit}
                onChange={(event) => setField("unit", event.target.value)}
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Greenhouse gas
              </Form.Label>
              <Form.Control
                aria-label="Factor greenhouse gas"
                value={form.greenhouse_gas}
                onChange={(event) =>
                  setField("greenhouse_gas", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                CO2e conversion basis *
              </Form.Label>
              <Form.Control
                aria-label="Factor conversion basis"
                value={form.co2e_conversion_basis}
                onChange={(event) =>
                  setField("co2e_conversion_basis", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">GWP version</Form.Label>
              <Form.Control
                aria-label="Factor GWP version"
                value={form.gwp_version}
                onChange={(event) =>
                  setField("gwp_version", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Geographic applicability *
              </Form.Label>
              <Form.Control
                aria-label="Factor geographic applicability"
                value={form.geographic_applicability}
                onChange={(event) =>
                  setField("geographic_applicability", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Country code
              </Form.Label>
              <Form.Control
                aria-label="Factor country"
                maxLength={2}
                value={form.country}
                onChange={(event) => setField("country", event.target.value)}
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Source organisation *
              </Form.Label>
              <Form.Control
                aria-label="Factor source organisation"
                value={form.source_organization}
                onChange={(event) =>
                  setField("source_organization", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Source reference *
              </Form.Label>
              <Form.Control
                aria-label="Factor source reference"
                value={form.source_reference}
                onChange={(event) =>
                  setField("source_reference", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Publication year *
              </Form.Label>
              <Form.Control
                type="number"
                aria-label="Factor publication year"
                value={form.publication_year}
                onChange={(event) =>
                  setField("publication_year", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Effective date
              </Form.Label>
              <Form.Control
                type="date"
                aria-label="Factor effective date"
                value={form.effective_date}
                onChange={(event) =>
                  setField("effective_date", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">Expiry date</Form.Label>
              <Form.Control
                type="date"
                aria-label="Factor expiry date"
                value={form.expiry_date}
                onChange={(event) =>
                  setField("expiry_date", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group>
              <Form.Label className="carbon-form-label">
                Methodology version
              </Form.Label>
              <Form.Control
                aria-label="Factor methodology version"
                value={form.methodology_version}
                onChange={(event) =>
                  setField("methodology_version", event.target.value)
                }
              />
            </Form.Group>
            <Form.Group className="w-100">
              <Form.Label className="carbon-form-label">Notes</Form.Label>
              <Form.Control
                as="textarea"
                rows={2}
                aria-label="Factor notes"
                value={form.notes}
                onChange={(event) => setField("notes", event.target.value)}
              />
            </Form.Group>
          </div>
          <p className="carbon-hint mt-3">
            Do not enter unverified values. Record the published source and
            geographic limitations so reviewers can assess applicability before
            approval.
          </p>
          <Button type="submit" variant="success" disabled={busy}>
            {busy ? "Submitting…" : "Submit for approval"}
          </Button>
        </Form>
      )}

      <Card className="carbon-card">
        <Card.Body>
          {loading ? (
            <Alert variant="info">Loading factors…</Alert>
          ) : factors.length === 0 ? (
            <div className="carbon-empty">
              No emission factors have been added yet.
            </div>
          ) : (
            <Table responsive className="carbon-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Category / activity</th>
                  <th>Value</th>
                  <th>Source</th>
                  <th>Applicability</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {factors.map((factor) => (
                  <tr key={factor.id}>
                    <td>{factor.name}</td>
                    <td>
                      {factor.category} / {factor.activity_type}
                      {factor.treatment_method &&
                        ` (${factor.treatment_method})`}
                    </td>
                    <td>
                      {factor.emission_value} {factor.unit}
                    </td>
                    <td>
                      <small>
                        {factor.source_organization}
                        <br />
                        {factor.source_reference} ({factor.publication_year})
                      </small>
                    </td>
                    <td>
                      <small>
                        {factor.geographic_applicability}
                        {factor.country && ` · ${factor.country}`}
                      </small>
                    </td>
                    <td>
                      <span className={statusClass(factor.approval_status)}>
                        {factor.approval_status}
                      </span>
                      {!factor.is_active && (
                        <div>
                          <Badge bg="secondary">inactive</Badge>
                        </div>
                      )}
                    </td>
                    <td>
                      <div className="d-flex gap-2 flex-wrap">
                        {factor.approval_status !== "approved" && (
                          <Button
                            size="sm"
                            variant="outline-success"
                            onClick={() => handleApprove(factor)}
                          >
                            Approve
                          </Button>
                        )}
                        {factor.is_active && (
                          <Button
                            size="sm"
                            variant="outline-danger"
                            onClick={() => handleDeactivate(factor)}
                          >
                            Deactivate
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Card.Body>
      </Card>

      <Row className="mt-3">
        <Col>
          <p className="carbon-footnote mb-0">
            Only approved, active factors are used by the calculation engine.
            Approval and edits are recorded in the factor audit log.
          </p>
        </Col>
      </Row>
    </div>
  );
};

export default CarbonFactorAdmin;
