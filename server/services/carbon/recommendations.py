"""Result-driven, category-specific recommendations.

Reduction potentials are illustrative planning estimates derived from the
assessment results, not independently verified savings.
"""

from decimal import Decimal

RULES = (
    {
        "category": "energy",
        "min_share": Decimal("0.20"),
        "rate": Decimal("0.10"),
        "title": "Improve energy efficiency",
        "description": (
            "Electricity and fuel are a major share of this footprint. Audit "
            "lighting, motors and appliances, and consider an energy-efficient "
            "equipment replacement plan."
        ),
    },
    {
        "category": "transport",
        "min_share": Decimal("0.15"),
        "rate": Decimal("0.15"),
        "title": "Reduce unnecessary vehicle travel",
        "description": (
            "Combine trips, improve vehicle maintenance and use public or shared "
            "transport where practical. Avoid counting both fuel and distance "
            "for the same journey."
        ),
    },
    {
        "category": "waste",
        "min_share": Decimal("0.10"),
        "rate": Decimal("0.20"),
        "title": "Improve waste segregation and material recovery",
        "description": (
            "Separate organic and recyclable streams at source, increase material "
            "recovery and avoid open dumping. Recycling and composting still "
            "produce emissions, so prevention comes first."
        ),
    },
    {
        "category": "water",
        "min_share": Decimal("0.05"),
        "rate": Decimal("0.10"),
        "title": "Improve water efficiency",
        "description": (
            "Fix leaks, reuse water where safe, and assess wastewater treatment "
            "options to reduce supply and treatment emissions."
        ),
    },
    {
        "category": "operations",
        "min_share": Decimal("0.10"),
        "rate": Decimal("0.08"),
        "title": "Strengthen sustainable procurement and logistics",
        "description": (
            "Review purchased materials, business travel and distribution routes, "
            "and prioritise lower-impact suppliers and consolidated shipments."
        ),
    },
    {
        "category": "agriculture",
        "min_share": Decimal("0.10"),
        "rate": Decimal("0.10"),
        "title": "Improve agricultural input management",
        "description": (
            "Use soil testing to optimise fertiliser, improve manure management "
            "and reduce residue burning using sector-specific practices."
        ),
    },
)


class RecommendationService:
    @staticmethod
    def generate(by_category, total_kg):
        """Return prioritised recommendations based on calculated results."""
        total = Decimal(str(total_kg))
        if total <= 0:
            return []
        results = []
        for rule in RULES:
            emissions = Decimal(str(by_category.get(rule["category"], 0)))
            if emissions <= 0:
                continue
            share = emissions / total
            if share < rule["min_share"]:
                continue
            results.append(
                {
                    "category": rule["category"],
                    "title": rule["title"],
                    "description": (
                        f"{rule['description']} This category contributes "
                        f"{float(share * 100):.1f}% of the calculated footprint. "
                        "Reduction potential is an illustrative planning estimate, "
                        "not a verified saving."
                    ),
                    "estimated_reduction_kg": float(
                        (emissions * rule["rate"]).quantize(Decimal("0.000001"))
                    ),
                    "priority": 0,
                }
            )
        results.sort(key=lambda item: item["estimated_reduction_kg"], reverse=True)
        for index, item in enumerate(results, start=1):
            item["priority"] = index
        return results
