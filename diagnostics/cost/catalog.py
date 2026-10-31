"""Parts catalog for hardware repair cost estimation."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Sequence

log = logging.getLogger(__name__)


class PartCategory(str, Enum):
    """Component category for catalog classification."""
    DISPLAY = "display"
    BATTERY = "battery"
    CAMERA = "camera"
    CHASSIS = "chassis"
    CHARGING_PORT = "charging_port"
    MOTHERBOARD = "motherboard"
    COOLING_HEATSINK = "cooling_heatsink"
    POWER_SUPPLY = "power_supply"


class PartQuality(str, Enum):
    """Grading of replacement parts."""
    OEM = "OEM"
    PREMIUM_AFTERMARKET = "PREMIUM_AFTERMARKET"
    STANDARD_AFTERMARKET = "STANDARD_AFTERMARKET"
    REFURBISHED = "REFURBISHED"


@dataclass(frozen=True)
class PartItem:
    """Catalog entry for an individual hardware part."""
    part_id: str
    sku: str
    name: str
    category: PartCategory
    device_models: tuple[str, ...]
    quality: PartQuality
    unit_cost_usd: float
    warranty_months: int
    in_stock: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "part_id": self.part_id,
            "sku": self.sku,
            "name": self.name,
            "category": self.category.value,
            "device_models": list(self.device_models),
            "quality": self.quality.value,
            "unit_cost_usd": round(self.unit_cost_usd, 2),
            "warranty_months": self.warranty_months,
            "in_stock": self.in_stock,
        }


class PartsCatalog:
    """In-memory parts catalog indexing compatible components."""

    def __init__(self, items: Sequence[PartItem] | None = None) -> None:
        self._parts: dict[str, PartItem] = {}
        if items:
            for p in items:
                self._parts[p.part_id] = p
        else:
            self._load_seed_catalog()

    def _load_seed_catalog(self) -> None:
        seed = [
            # Smartphone parts
            PartItem("part_scr_oled_01", "SKU-DISP-OLED", "Snapdragon HD OLED Display Panel",
                     PartCategory.DISPLAY, ("smartphone", "generic_phone"), PartQuality.OEM, 119.0, 12, True),
            PartItem("part_scr_am_01", "SKU-DISP-AM", "Premium Aftermarket Display Glass",
                     PartCategory.DISPLAY, ("smartphone", "generic_phone"), PartQuality.PREMIUM_AFTERMARKET, 69.0, 6, True),
            PartItem("part_bat_01", "SKU-BATT-4500", "5000mAh High-Density Battery Cell",
                     PartCategory.BATTERY, ("smartphone", "generic_phone"), PartQuality.OEM, 45.0, 12, True),
            PartItem("part_cam_01", "SKU-CAM-50MP", "50MP Primary Optical Camera Module",
                     PartCategory.CAMERA, ("smartphone", "generic_phone"), PartQuality.OEM, 55.0, 12, True),
            PartItem("part_lens_01", "SKU-LENS-SAPH", "Sapphire Camera Lens Cover",
                     PartCategory.CAMERA, ("smartphone", "generic_phone"), PartQuality.OEM, 18.0, 24, True),
            PartItem("part_chas_01", "SKU-CHAS-ALUM", "Aerospace Aluminum Frame Housing",
                     PartCategory.CHASSIS, ("smartphone", "generic_phone"), PartQuality.OEM, 65.0, 12, True),
            PartItem("part_port_01", "SKU-PORT-USBC", "USB-C Fast-Charging Sub-Board",
                     PartCategory.CHARGING_PORT, ("smartphone", "generic_phone"), PartQuality.OEM, 22.0, 12, True),
            # Laptop / Monitor parts
            PartItem("part_lap_scr_01", "SKU-LAP-DISP", "14-inch 120Hz IPS Monitor/Laptop Panel",
                     PartCategory.DISPLAY, ("monitor", "laptop"), PartQuality.OEM, 145.0, 12, True),
            PartItem("part_lap_bat_01", "SKU-LAP-BATT", "70Wh 4-Cell Laptop Battery Pack",
                     PartCategory.BATTERY, ("laptop",), PartQuality.OEM, 85.0, 12, True),
            PartItem("part_psu_01", "SKU-PSU-65W", "Internal Regulated Power Supply Unit",
                     PartCategory.POWER_SUPPLY, ("monitor", "printer", "router"), PartQuality.OEM, 38.0, 12, True),
            # Network / Router parts
            PartItem("part_rtr_ant_01", "SKU-RTR-ANT", "Tri-Band High-Gain Antenna Assembly",
                     PartCategory.CHASSIS, ("router",), PartQuality.OEM, 19.0, 12, True),
            PartItem("part_rtr_heatsink_01", "SKU-RTR-HEAT", "Copper Vapor Chamber Heatsink",
                     PartCategory.COOLING_HEATSINK, ("router", "laptop"), PartQuality.OEM, 25.0, 24, True),
        ]
        for p in seed:
            self._parts[p.part_id] = p

    def get_part(self, part_id: str) -> PartItem | None:
        return self._parts.get(part_id)

    def find_compatible_parts(
        self,
        device_id: str,
        category: PartCategory | None = None,
        quality: PartQuality | None = None,
    ) -> list[PartItem]:
        """Filters catalog by device model compatibility, category, and quality."""
        results: list[PartItem] = []
        for p in self._parts.values():
            if device_id not in p.device_models and "generic_phone" not in p.device_models:
                continue
            if category is not None and p.category is not category:
                continue
            if quality is not None and p.quality is not quality:
                continue
            results.append(p)
        return sorted(results, key=lambda p: p.unit_cost_usd)

    def all_parts(self) -> list[PartItem]:
        return list(self._parts.values())
