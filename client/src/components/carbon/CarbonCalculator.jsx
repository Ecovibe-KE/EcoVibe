import React, { useEffect, useMemo, useState } from "react";
import { Alert, Button, Card, Col, Form, Row } from "react-bootstrap";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "react-toastify";
import {
  calculateFootprint,
  createCarbonAssessment,
  getCarbonCategories,
  listCarbonEmissionFactors,
} from "../../api/services/carbon";
import CarbonResultsView from "./CarbonResultsView";
import "../../css/Carbon.css";

const emptyActivity = () => ({
  category: "energy",
  activity_type: "electricity",
  quantity: "",
  unit: "",
  description: "",
  waste_method: "",
  fuel_type: "",
  fuel_litres: "",
  distance_km: "",
});

const emptyForm = () => ({
  assessment_type: "personal",
  subject_name: "",
  country: "KE",
  county: "",
  industry: "",
  organization_name: "",
  organization_size: "",
  reporting_period: "",
  start_date: "",
  end_date: "",
  activities: [emptyActivity()],
});

const messageOf = (error, fallback) => error?.message || fallback;

const CarbonCalculator = () => {
  const navigate = useNavigate();
  const [form, setForm] = useState(emptyForm);
  const [catalog, setCatalog] = useState({
    categories: [],
    assessment_types: [],
    waste_methods: [],
  });
  const [factors, setFactors] = useState([]);
  const [loadingCatalog, setLoadingCatalog] = useState(true);
  const [catalogError, setCatalogError] = useState("");
  const [formError, setFormError] = useState("");
  const [results, setResults] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const [categoriesResponse, factorsResponse] = await Promise.all([
          getCarbonCategories(),
          listCarbonEmissionFactors({ per_page: 100 }),
        ]);
        if (!active) return;
        const loadedCatalog = categoriesResponse.data || {
          categories: [],
          assessment_types: [],
          waste_methods: [],
        };
        const loadedFactors = factorsResponse.data?.emission_factors || [];
        setCatalog(loadedCatalog);
        setFactors(loadedFactors);
        // Prefill the first activity from documented factor records so the
        // form starts with a usable unit without embedding any factor values.
        setForm((previous) => ({
          ...previous,
          activities: previous.activities.map((activity) => {
            const types =
              loadedCatalog.categories.find(
                (item) => item.key === activity.category,
              )?.activity_types || [];
            const activityType = activity.activity_type || types[0] || "";
            const units = Array.from(
              new Set(
                loadedFactors
                  .filter(
                    (factor) =>
                      factor.category === activity.category &&
                      factor.activity_type === activityType,
                  )
                  .map((factor) => factor.unit),
              ),
            );
            return {
              ...activity,
              activity_type: activityType,
              unit: activity.unit || units[0] || "",
            };
          }),
        }));
      } catch (error) {
        if (active)
          setCatalogError(
            messageOf(error, "Could not load calculator options"),
          );
      } finally {
        if (active) setLoadingCatalog(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, []);

  const activityTypesFor = (category) =>
    catalog.categories.find((item) => item.key === category)?.activity_types ||
    [];

  const unitsFor = (category, activityType) =>
    Array.from(
      new Set(
        factors
          .filter(
            (factor) =>
              factor.category === category &&
              factor.activity_type === activityType,
          )
          .map((factor) => factor.unit),
      ),
    );

  const fuelTypes = useMemo(
    () =>
      Array.from(
        new Set(
          factors
            .filter((factor) => factor.category === "energy")
            .map((factor) => factor.activity_type)
            .filter((type) => type !== "electricity"),
        ),
      ),
    [factors],
  );

  const setField = (field, value) =>
    setForm((previous) => ({ ...previous, [field]: value }));

  const setActivityField = (index, field, value) => {
    setForm((previous) => {
      const activities = [...previous.activities];
      const activity = { ...activities[index], [field]: value };
      if (field === "category") {
        const firstType = activityTypesFor(value)[0] || "";
        activity.activity_type = firstType;
        activity.unit = unitsFor(value, firstType)[0] || "";
        activity.waste_method = "";
        activity.fuel_type = "";
        activity.fuel_litres = "";
        activity.distance_km = "";
      }
      if (field === "activity_type") {
        activity.unit = unitsFor(activity.category, value)[0] || "";
      }
      activities[index] = activity;
      return { ...previous, activities };
    });
  };

  const addActivity = () =>
    setForm((previous) => {
      const template = emptyActivity();
      const firstType = activityTypesFor(template.category)[0] || "";
      template.activity_type = firstType;
      template.unit = unitsFor(template.category, firstType)[0] || "";
      return { ...previous, activities: [...previous.activities, template] };
    });

  const removeActivity = (index) =>
    setForm((previous) => ({
      ...previous,
      activities: previous.activities.filter(
        (_, position) => position !== index,
      ),
    }));

  const buildPayload = () => {
    const activities = form.activities.map((activity) => {
      const item = {
        category: activity.category,
        activity_type: activity.activity_type,
        quantity: Number(activity.quantity),
        unit: String(activity.unit).trim(),
      };
      if (activity.description) item.description = activity.description;
      if (activity.category === "waste" && activity.waste_method) {
        item.waste_method = activity.waste_method;
      }
      if (activity.category === "transport") {
        // Backend uses fuel data in preference to distance to prevent double
        // counting the same journey.
        if (activity.fuel_type) item.fuel_type = activity.fuel_type;
        if (activity.fuel_litres !== "") {
          item.fuel_litres = Number(activity.fuel_litres);
        } else if (activity.distance_km !== "") {
          item.distance_km = Number(activity.distance_km);
        }
      }
      return item;
    });

    const payload = {
      assessment_type: form.assessment_type,
      subject_name: form.subject_name.trim(),
      country: form.country.trim().toUpperCase(),
      activities,
    };
    [
      "county",
      "industry",
      "organization_name",
      "organization_size",
      "reporting_period",
      "start_date",
      "end_date",
    ].forEach((field) => {
      if (form[field]) payload[field] = form[field];
    });
    return payload;
  };

  const validate = (requireSubject) => {
    if (requireSubject && !form.subject_name.trim()) {
      return "Enter a subject name before saving the assessment.";
    }
    if (!form.activities.length) {
      return "Add at least one activity.";
    }
    const invalid = form.activities.find(
      (activity) =>
        !activity.category ||
        !activity.activity_type ||
        activity.quantity === "" ||
        !Number.isFinite(Number(activity.quantity)) ||
        Number(activity.quantity) < 0 ||
        !String(activity.unit).trim(),
    );
    if (invalid) {
      return "Every activity needs a category, type, non-negative quantity and unit.";
    }
    return "";
  };

  const handlePreview = async () => {
    const validation = validate(false);
    if (validation) {
      setFormError(validation);
      return;
    }
    setFormError("");
    setBusy(true);
    try {
      const response = await calculateFootprint(buildPayload());
      setResults(response.data);
      toast.success("Footprint calculated");
    } catch (error) {
      setFormError(messageOf(error, "Could not calculate this footprint"));
    } finally {
      setBusy(false);
    }
  };

  const handleSave = async () => {
    const validation = validate(true);
    if (validation) {
      setFormError(validation);
      return;
    }
    setFormError("");
    setBusy(true);
    try {
      const response = await createCarbonAssessment(buildPayload());
      toast.success("Assessment saved");
      navigate(
        `/dashboard/carbon/assessments/${response.data?.assessment?.id}`,
      );
    } catch (error) {
      setFormError(messageOf(error, "Could not save this assessment"));
    } finally {
      setBusy(false);
    }
  };

  const handleReset = () => {
    setForm(emptyForm());
    setResults(null);
    setFormError("");
  };

  return (
    <div className="carbon-page">
      <div className="carbon-page-header">
        <div>
          <h2>Carbon footprint calculator</h2>
          <p className="text-muted mb-0">
            Estimate emissions across energy, transport, waste, water,
            operations and agriculture using administrator-approved emission
            factors.
          </p>
        </div>
        <Link
          className="btn btn-outline-success"
          to="/dashboard/carbon/history"
        >
          View assessment history
        </Link>
      </div>

      {loadingCatalog && (
        <Alert variant="info">Loading calculator options…</Alert>
      )}
      {catalogError && <Alert variant="danger">{catalogError}</Alert>}
      {formError && (
        <Alert variant="danger" dismissible onClose={() => setFormError("")}>
          {formError}
        </Alert>
      )}

      <Card className="carbon-card">
        <Card.Body>
          <div className="carbon-form-section">
            <div className="carbon-form-section-title">Assessment details</div>
            <Row className="g-3">
              <Col md={4}>
                <Form.Label className="carbon-form-label">
                  Assessment type
                </Form.Label>
                <Form.Select
                  aria-label="Assessment type"
                  value={form.assessment_type}
                  onChange={(event) =>
                    setField("assessment_type", event.target.value)
                  }
                >
                  {(catalog.assessment_types.length
                    ? catalog.assessment_types
                    : ["personal"]
                  ).map((type) => (
                    <option key={type} value={type}>
                      {type.charAt(0).toUpperCase() + type.slice(1)}
                    </option>
                  ))}
                </Form.Select>
              </Col>
              <Col md={4}>
                <Form.Label className="carbon-form-label">
                  Subject name{" "}
                  {form.assessment_type !== "personal" && "(required to save)"}
                </Form.Label>
                <Form.Control
                  aria-label="Subject name"
                  value={form.subject_name}
                  placeholder="e.g. Main office, Fleet operations"
                  onChange={(event) =>
                    setField("subject_name", event.target.value)
                  }
                />
              </Col>
              <Col md={4}>
                <Form.Label className="carbon-form-label">
                  Country code
                </Form.Label>
                <Form.Control
                  aria-label="Country code"
                  value={form.country}
                  maxLength={2}
                  onChange={(event) => setField("country", event.target.value)}
                />
              </Col>
              <Col md={4}>
                <Form.Label className="carbon-form-label">
                  County / region
                </Form.Label>
                <Form.Control
                  aria-label="County"
                  value={form.county}
                  onChange={(event) => setField("county", event.target.value)}
                />
              </Col>
              <Col md={4}>
                <Form.Label className="carbon-form-label">
                  Reporting period label
                </Form.Label>
                <Form.Control
                  aria-label="Reporting period"
                  value={form.reporting_period}
                  placeholder="e.g. Q1 2026"
                  onChange={(event) =>
                    setField("reporting_period", event.target.value)
                  }
                />
              </Col>
              <Col md={4}>
                <Form.Label className="carbon-form-label">
                  Industry (optional)
                </Form.Label>
                <Form.Control
                  aria-label="Industry"
                  value={form.industry}
                  onChange={(event) => setField("industry", event.target.value)}
                />
              </Col>
              {(form.assessment_type === "business" ||
                form.assessment_type === "organizational") && (
                <>
                  <Col md={4}>
                    <Form.Label className="carbon-form-label">
                      Organisation name
                    </Form.Label>
                    <Form.Control
                      aria-label="Organisation name"
                      value={form.organization_name}
                      onChange={(event) =>
                        setField("organization_name", event.target.value)
                      }
                    />
                  </Col>
                  <Col md={4}>
                    <Form.Label className="carbon-form-label">
                      Organisation size
                    </Form.Label>
                    <Form.Control
                      aria-label="Organisation size"
                      placeholder="e.g. 50-200 employees"
                      value={form.organization_size}
                      onChange={(event) =>
                        setField("organization_size", event.target.value)
                      }
                    />
                  </Col>
                </>
              )}
              <Col md={4}>
                <Form.Label className="carbon-form-label">
                  Start date (optional)
                </Form.Label>
                <Form.Control
                  type="date"
                  aria-label="Start date"
                  value={form.start_date}
                  onChange={(event) =>
                    setField("start_date", event.target.value)
                  }
                />
              </Col>
              <Col md={4}>
                <Form.Label className="carbon-form-label">
                  End date (optional)
                </Form.Label>
                <Form.Control
                  type="date"
                  aria-label="End date"
                  value={form.end_date}
                  onChange={(event) => setField("end_date", event.target.value)}
                />
              </Col>
            </Row>
          </div>

          <div className="carbon-form-section">
            <div className="d-flex justify-content-between align-items-center mb-3">
              <div className="carbon-form-section-title mb-0">
                Activity data
              </div>
              <Button variant="outline-success" size="sm" onClick={addActivity}>
                Add activity
              </Button>
            </div>
            <p className="carbon-hint mb-3">
              Units shown are suggested from approved factors. Emission factor
              values are managed by administrators and are never entered or
              embedded here.
            </p>
            {form.activities.map((activity, index) => {
              const types = activityTypesFor(activity.category);
              const unitSuggestions = unitsFor(
                activity.category,
                activity.activity_type,
              );
              return (
                <div className="carbon-activity" key={index}>
                  <div className="carbon-activity-heading">
                    <span>Activity {index + 1}</span>
                    {form.activities.length > 1 && (
                      <Button
                        variant="link"
                        size="sm"
                        className="text-danger p-0"
                        onClick={() => removeActivity(index)}
                      >
                        Remove
                      </Button>
                    )}
                  </div>
                  <Row className="g-3">
                    <Col md={4}>
                      <Form.Label className="carbon-form-label">
                        Category
                      </Form.Label>
                      <Form.Select
                        aria-label={`Category ${index + 1}`}
                        value={activity.category}
                        onChange={(event) =>
                          setActivityField(
                            index,
                            "category",
                            event.target.value,
                          )
                        }
                      >
                        {catalog.categories.map((item) => (
                          <option key={item.key} value={item.key}>
                            {item.label}
                          </option>
                        ))}
                      </Form.Select>
                    </Col>
                    <Col md={4}>
                      <Form.Label className="carbon-form-label">
                        Activity type
                      </Form.Label>
                      <Form.Select
                        aria-label={`Activity type ${index + 1}`}
                        value={activity.activity_type}
                        onChange={(event) =>
                          setActivityField(
                            index,
                            "activity_type",
                            event.target.value,
                          )
                        }
                      >
                        {types.map((type) => (
                          <option key={type} value={type}>
                            {type.replaceAll("_", " ")}
                          </option>
                        ))}
                      </Form.Select>
                    </Col>
                    <Col md={2}>
                      <Form.Label className="carbon-form-label">
                        Quantity
                      </Form.Label>
                      <Form.Control
                        type="number"
                        min="0"
                        step="any"
                        aria-label={`Quantity ${index + 1}`}
                        value={activity.quantity}
                        onChange={(event) =>
                          setActivityField(
                            index,
                            "quantity",
                            event.target.value,
                          )
                        }
                      />
                    </Col>
                    <Col md={2}>
                      <Form.Label className="carbon-form-label">
                        Unit
                      </Form.Label>
                      <Form.Control
                        list={`carbon-units-${index}`}
                        aria-label={`Unit ${index + 1}`}
                        value={activity.unit}
                        placeholder="e.g. kWh"
                        onChange={(event) =>
                          setActivityField(index, "unit", event.target.value)
                        }
                      />
                      <datalist id={`carbon-units-${index}`}>
                        {unitSuggestions.map((unit) => (
                          <option key={unit} value={unit} />
                        ))}
                      </datalist>
                    </Col>
                    <Col md={12}>
                      <Form.Label className="carbon-form-label">
                        Description (optional)
                      </Form.Label>
                      <Form.Control
                        aria-label={`Description ${index + 1}`}
                        value={activity.description}
                        placeholder="Optional note describing this activity"
                        onChange={(event) =>
                          setActivityField(
                            index,
                            "description",
                            event.target.value,
                          )
                        }
                      />
                    </Col>
                    {activity.category === "waste" && (
                      <Col md={4}>
                        <Form.Label className="carbon-form-label">
                          Waste management method
                        </Form.Label>
                        <Form.Select
                          aria-label={`Waste method ${index + 1}`}
                          value={activity.waste_method}
                          onChange={(event) =>
                            setActivityField(
                              index,
                              "waste_method",
                              event.target.value,
                            )
                          }
                        >
                          <option value="">Select a method</option>
                          {catalog.waste_methods.map((method) => (
                            <option key={method} value={method}>
                              {method.replaceAll("_", " ")}
                            </option>
                          ))}
                        </Form.Select>
                      </Col>
                    )}
                    {activity.category === "transport" && (
                      <>
                        <Col md={4}>
                          <Form.Label className="carbon-form-label">
                            Fuel type (optional, fuel-based method)
                          </Form.Label>
                          <Form.Select
                            aria-label={`Fuel type ${index + 1}`}
                            value={activity.fuel_type}
                            onChange={(event) =>
                              setActivityField(
                                index,
                                "fuel_type",
                                event.target.value,
                              )
                            }
                          >
                            <option value="">Use distance-based factor</option>
                            {fuelTypes.map((type) => (
                              <option key={type} value={type}>
                                {type.replaceAll("_", " ")}
                              </option>
                            ))}
                          </Form.Select>
                        </Col>
                        <Col md={4}>
                          <Form.Label className="carbon-form-label">
                            Fuel consumed (litres)
                          </Form.Label>
                          <Form.Control
                            type="number"
                            min="0"
                            step="any"
                            aria-label={`Fuel litres ${index + 1}`}
                            value={activity.fuel_litres}
                            onChange={(event) =>
                              setActivityField(
                                index,
                                "fuel_litres",
                                event.target.value,
                              )
                            }
                          />
                        </Col>
                        <Col md={4}>
                          <Form.Label className="carbon-form-label">
                            Distance (km)
                          </Form.Label>
                          <Form.Control
                            type="number"
                            min="0"
                            step="any"
                            aria-label={`Distance ${index + 1}`}
                            value={activity.distance_km}
                            onChange={(event) =>
                              setActivityField(
                                index,
                                "distance_km",
                                event.target.value,
                              )
                            }
                          />
                        </Col>
                        <Col md={12}>
                          <p className="carbon-hint mb-0">
                            When fuel data is supplied, the distance-based value
                            is not used, preventing double counting of the same
                            journey.
                          </p>
                        </Col>
                      </>
                    )}
                  </Row>
                </div>
              );
            })}
          </div>

          <div className="carbon-actions">
            <Button variant="success" onClick={handleSave} disabled={busy}>
              {busy ? "Working…" : "Calculate & save assessment"}
            </Button>
            <Button
              variant="outline-success"
              onClick={handlePreview}
              disabled={busy}
            >
              Preview without saving
            </Button>
            <Button variant="link" onClick={handleReset} disabled={busy}>
              Reset form
            </Button>
          </div>
        </Card.Body>
      </Card>

      {results && (
        <div className="mt-4">
          <Alert variant="info">
            This is a preview and has not been saved. Use “Calculate &amp; save
            assessment” to keep it in your history and enable the CSV report.
          </Alert>
          <CarbonResultsView
            results={results}
            recommendations={results.recommendations || []}
            assessment={form}
          />
        </div>
      )}
    </div>
  );
};

export default CarbonCalculator;
