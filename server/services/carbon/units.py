"""Unit normalisation for carbon calculations.

Only physically equivalent conversions are supported. Converting activity
units that require external assumptions (for example spend to kWh using a
tariff, or fuel mass to volume using a density) is deliberately not allowed;
an administrator-configured factor for the supplied unit is required.
"""

from decimal import Decimal, InvalidOperation

UNIT_DIMENSIONS = {
    "g": "mass",
    "kg": "mass",
    "kilogram": "mass",
    "kilograms": "mass",
    "tonne": "mass",
    "tonnes": "mass",
    "t": "mass",
    "litre": "volume",
    "litres": "volume",
    "l": "volume",
    "m3": "volume",
    "cubic_metre": "volume",
    "cubic_metres": "volume",
    "kwh": "energy",
    "mwh": "energy",
    "km": "distance",
    "kilometre": "distance",
    "kilometres": "distance",
    "miles": "distance",
    "piece": "count",
    "unit": "count",
}

UNIT_ALIASES = {
    "kilogram": "kg",
    "kilograms": "kg",
    "tonnes": "tonne",
    "t": "tonne",
    "litres": "litre",
    "l": "litre",
    "cubic_metre": "m3",
    "cubic_metres": "m3",
    "kwh": "kwh",
    "mwh": "mwh",
    "kilometre": "km",
    "kilometres": "km",
}

# Multipliers to a base unit of each dimension.
TO_BASE = {
    "mass": {"g": Decimal("0.001"), "kg": Decimal("1"), "tonne": Decimal("1000")},
    "volume": {"litre": Decimal("1"), "m3": Decimal("1000")},
    "energy": {"kwh": Decimal("1"), "mwh": Decimal("1000")},
    "distance": {"km": Decimal("1"), "miles": Decimal("1.609344")},
    "count": {"piece": Decimal("1"), "unit": Decimal("1")},
}


class UnitConversionError(ValueError):
    """Raised when an activity cannot be converted to a factor's unit."""


def canonical_unit(unit):
    if not isinstance(unit, str) or not unit.strip():
        raise UnitConversionError("A measurement unit is required")
    key = unit.strip().lower()
    if key not in UNIT_DIMENSIONS:
        raise UnitConversionError(f"Unsupported measurement unit: {unit}")
    return UNIT_ALIASES.get(key, key)


def unit_dimension(unit):
    return UNIT_DIMENSIONS.get(canonical_unit(unit))


def normalize_quantity(quantity, from_unit, to_unit):
    """Return ``quantity`` expressed in ``to_unit`` as a Decimal."""
    if quantity is None or isinstance(quantity, bool):
        raise UnitConversionError("Activity quantity is required")
    try:
        value = Decimal(str(quantity))
    except (InvalidOperation, ValueError):
        raise UnitConversionError(f"Invalid activity quantity: {quantity}")
    if not value.is_finite() or value < 0:
        raise UnitConversionError(
            "Activity quantity must be a finite, non-negative number"
        )

    source = canonical_unit(from_unit)
    target = canonical_unit(to_unit)
    source_dim = UNIT_DIMENSIONS[source]
    target_dim = UNIT_DIMENSIONS[target]
    if source_dim != target_dim:
        raise UnitConversionError(
            f"Cannot convert {source} ({source_dim}) to {target} ({target_dim})"
        )
    if source_dim == "count" and source != target:
        raise UnitConversionError(f"Cannot convert {source} to {target}")
    base_value = value * TO_BASE[source_dim][source]
    return base_value / TO_BASE[target_dim][target]
