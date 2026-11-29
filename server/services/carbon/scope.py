"""GHG Protocol scope classification.

Only activities with a recognised methodology are assigned a scope. Unmapped
activities return ``None`` rather than being forced into an inappropriate
scope. Personal footprints do not use organisational scopes.
"""

SCOPE_1 = "scope1"
SCOPE_2 = "scope2"
SCOPE_3 = "scope3"

SCOPE_MAP = {
    ("energy", "electricity"): SCOPE_2,
    ("energy", "diesel"): SCOPE_1,
    ("energy", "petrol"): SCOPE_1,
    ("energy", "lpg"): SCOPE_1,
    ("energy", "kerosene"): SCOPE_1,
    ("energy", "charcoal"): SCOPE_1,
    ("energy", "firewood"): SCOPE_1,
    ("energy", "generator"): SCOPE_1,
    ("transport", "private_vehicle"): SCOPE_1,
    ("transport", "company_vehicle"): SCOPE_1,
    ("transport", "motorcycle"): SCOPE_1,
    ("transport", "public_transport"): SCOPE_3,
    ("transport", "bus_matatu"): SCOPE_3,
    ("transport", "train"): SCOPE_3,
    ("transport", "domestic_flight"): SCOPE_3,
    ("transport", "international_flight"): SCOPE_3,
    ("transport", "delivery_logistics"): SCOPE_3,
    ("water", "municipal_water"): SCOPE_3,
    ("water", "borehole"): SCOPE_1,
    ("water", "private_provider"): SCOPE_3,
    ("water", "wastewater"): SCOPE_3,
    ("waste", "organic"): SCOPE_3,
    ("waste", "plastic"): SCOPE_3,
    ("waste", "paper_cardboard"): SCOPE_3,
    ("waste", "glass"): SCOPE_3,
    ("waste", "metal"): SCOPE_3,
    ("waste", "electronic"): SCOPE_3,
    ("waste", "textile"): SCOPE_3,
    ("waste", "general"): SCOPE_3,
    ("operations", "refrigerants"): SCOPE_1,
    ("operations", "manufacturing"): SCOPE_1,
    ("operations", "industrial_processing"): SCOPE_1,
    ("operations", "business_travel"): SCOPE_3,
    ("operations", "employee_commuting"): SCOPE_3,
    ("operations", "purchased_materials"): SCOPE_3,
    ("operations", "product_distribution"): SCOPE_3,
    ("agriculture", "fertilizer"): SCOPE_1,
    ("agriculture", "livestock"): SCOPE_1,
    ("agriculture", "agricultural_fuel"): SCOPE_1,
    ("agriculture", "irrigation_energy"): SCOPE_2,
    ("agriculture", "manure"): SCOPE_1,
    ("agriculture", "crop_residue"): SCOPE_1,
    ("agriculture", "agricultural_waste"): SCOPE_3,
}


def classify_scope(category, activity_type, assessment_type="personal"):
    if assessment_type == "personal":
        return None
    return SCOPE_MAP.get((category, activity_type))
