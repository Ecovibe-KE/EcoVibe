// API service layer for the carbon footprint calculator.
import api from "../axiosConfig";
import { ENDPOINTS } from "../endpoints";

const buildQuery = (params = {}) => {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      query.append(key, value);
    }
  });
  return query.toString();
};

const withQuery = (path, params) => {
  const query = buildQuery(params);
  return query ? `${path}?${query}` : path;
};

const normalizeError = (error) => {
  if (error?.data?.message) return new Error(error.data.message);
  if (error?.message) return new Error(error.message);
  if (typeof error === "string") return new Error(error);
  return new Error("Carbon calculator request failed");
};

const request = async (method, path, options = {}) => {
  try {
    const response = await api.request({ method, url: path, ...options });
    return response.data;
  } catch (error) {
    console.error(`Carbon API ${method} ${path} failed:`, error);
    throw normalizeError(error);
  }
};

// -------------------- Public calculator APIs -------------------- //

export const getCarbonCategories = () =>
  request("get", ENDPOINTS.carbonCategories);

export const calculateFootprint = (payload) =>
  request("post", ENDPOINTS.carbonCalculate, { data: payload });

export const createCarbonAssessment = (payload) =>
  request("post", ENDPOINTS.carbonAssessments, { data: payload });

export const listCarbonAssessments = (params = {}) =>
  request("get", withQuery(ENDPOINTS.carbonAssessments, params));

export const getCarbonAssessment = (id) =>
  request("get", ENDPOINTS.carbonAssessmentById(id));

export const getCarbonResults = (id) =>
  request("get", ENDPOINTS.carbonAssessmentResults(id));

export const getCarbonRecommendations = (id) =>
  request("get", ENDPOINTS.carbonRecommendations(id));

export const deleteCarbonAssessment = (id) =>
  request("delete", ENDPOINTS.carbonAssessmentById(id));

export const listCarbonEmissionFactors = (params = {}) =>
  request("get", withQuery(ENDPOINTS.carbonEmissionFactors, params));

// The report is fetched with the same JWT interceptor as every other API
// call; the server enforces owner/admin authorisation before streaming it.
export const downloadCarbonReport = async (id) => {
  try {
    const response = await api.get(ENDPOINTS.carbonAssessmentReport(id), {
      responseType: "blob",
    });
    return response.data;
  } catch (error) {
    console.error(`Carbon report download failed for ${id}:`, error);
    throw normalizeError(error);
  }
};

// -------------------- Administrator APIs -------------------- //

export const getAdminCarbonAssessments = (params = {}) =>
  request("get", withQuery(ENDPOINTS.adminCarbonAssessments, params));

export const getAdminEmissionFactors = () =>
  request("get", ENDPOINTS.adminCarbonEmissionFactors);

export const createEmissionFactor = (payload) =>
  request("post", ENDPOINTS.adminCarbonEmissionFactors, { data: payload });

export const updateEmissionFactor = (id, payload) =>
  request("put", ENDPOINTS.adminCarbonEmissionFactorById(id), {
    data: payload,
  });

export const approveEmissionFactor = (id) =>
  request("post", ENDPOINTS.adminCarbonEmissionFactorApprove(id));

export const deactivateEmissionFactor = (id) =>
  request("delete", ENDPOINTS.adminCarbonEmissionFactorById(id));
