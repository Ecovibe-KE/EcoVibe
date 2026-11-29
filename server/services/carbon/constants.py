"""Constants for the carbon calculator.

These are methodological identifiers and category definitions only. Actual
emission factors are administrator-managed records in ``emission_factors``.
"""

ENGINE_VERSION = "1.0.0"
METHODOLOGY_VERSION = "EcoVibe GHG Protocol / IPCC AR5 GWP100 v1.0"

ASSESSMENT_TYPES = ("personal", "business", "organizational")

CATEGORIES = [
    {
        "key": "energy",
        "label": "Energy consumption",
        "description": "Purchased electricity and fuel combustion.",
        "activity_types": [
            "electricity",
            "diesel",
            "petrol",
            "lpg",
            "kerosene",
            "charcoal",
            "firewood",
            "generator",
            "other",
        ],
    },
    {
        "key": "transport",
        "label": "Transportation",
        "description": "Private, public, company and logistics transport.",
        "activity_types": [
            "private_vehicle",
            "motorcycle",
            "bus_matatu",
            "train",
            "domestic_flight",
            "international_flight",
            "company_vehicle",
            "delivery_logistics",
            "public_transport",
        ],
    },
    {
        "key": "waste",
        "label": "Waste management",
        "description": "Waste generation and treatment routes.",
        "activity_types": [
            "organic",
            "plastic",
            "paper_cardboard",
            "glass",
            "metal",
            "electronic",
            "textile",
            "general",
        ],
    },
    {
        "key": "water",
        "label": "Water consumption",
        "description": "Water supply and wastewater treatment.",
        "activity_types": [
            "municipal_water",
            "borehole",
            "private_provider",
            "wastewater",
        ],
    },
    {
        "key": "operations",
        "label": "Business and industrial operations",
        "description": "Scope 1, 2 and 3 operational activities.",
        "activity_types": [
            "manufacturing",
            "industrial_processing",
            "refrigerants",
            "purchased_materials",
            "product_distribution",
            "business_travel",
            "employee_commuting",
        ],
    },
    {
        "key": "agriculture",
        "label": "Agriculture and food systems",
        "description": "Agricultural activities using sector-specific methodologies.",
        "activity_types": [
            "fertilizer",
            "livestock",
            "agricultural_fuel",
            "irrigation_energy",
            "crop_residue",
            "manure",
            "agricultural_waste",
            "land_use",
        ],
    },
]

WASTE_METHODS = (
    "landfill",
    "open_dumping",
    "incineration",
    "recycling",
    "composting",
    "anaerobic_digestion",
    "reuse",
)

# Method aliases used to normalise user input before factor lookup.
WASTE_METHOD_ALIASES = {
    "landfill": "landfill",
    "land_fill": "landfill",
    "open_dumping": "open_dumping",
    "open_dump": "open_dumping",
    "dumping": "open_dumping",
    "incineration": "incineration",
    "incinerate": "incineration",
    "combustion": "incineration",
    "recycling": "recycling",
    "recycle": "recycling",
    "composting": "composting",
    "compost": "composting",
    "anaerobic_digestion": "anaerobic_digestion",
    "anaerobic": "anaerobic_digestion",
    "reuse": "reuse",
    "re_use": "reuse",
    "recovery": "reuse",
}

DIVERSION_METHODS = ("recycling", "composting", "anaerobic_digestion", "reuse")
RECYCLING_METHODS = ("recycling", "reuse")
