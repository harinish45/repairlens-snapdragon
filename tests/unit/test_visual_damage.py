"""Unit tests for visual damage detection pipeline."""
import io
import numpy as np
import pytest
from PIL import Image

from ai.vision.damage_detector import (
    BoundingBox,
    DamageDetectionPipeline,
    DamageDetectionResult,
    DamageFinding,
    DamageType,
    SeverityLevel,
)


def test_bounding_box_geometry():
    bbox = BoundingBox(0.1, 0.2, 0.5, 0.8)
    assert bbox.width == pytest.approx(0.4)
    assert bbox.height == pytest.approx(0.6)
    assert bbox.area_pct == pytest.approx(24.0)
    px = bbox.to_pixel_box(1000, 1000)
    assert px == (100, 200, 500, 800)


def test_detect_clean_frame():
    pipeline = DamageDetectionPipeline()
    # Uniform smooth gray surface (clean smartphone back/front)
    clean_arr = np.full((400, 400, 3), 120, dtype=np.uint8)
    res = pipeline.detect_from_array(clean_arr)

    assert isinstance(res, DamageDetectionResult)
    assert res.image_width == 400
    assert res.image_height == 400
    assert len(res.findings) == 0
    assert res.overall_severity is SeverityLevel.COSMETIC
    assert "No structural cracks" in res.summary


def test_detect_screen_crack_high_gradient():
    pipeline = DamageDetectionPipeline()
    arr = np.full((400, 400, 3), 20, dtype=np.uint8)
    # Add high-contrast fracture grid representing spiderweb or shatter
    for i in range(0, 400, 8):
        arr[i, :, :] = 255
        arr[:, i, :] = 255

    res = pipeline.detect_from_array(arr)
    assert len(res.findings) > 0
    crack_findings = [f for f in res.findings if "crack" in f.damage_type.value or "shatter" in f.damage_type.value]
    assert len(crack_findings) > 0
    top = crack_findings[0]
    assert top.confidence >= 0.80
    assert top.severity in (SeverityLevel.SEVERE, SeverityLevel.CRITICAL)


def test_detect_from_bytes():
    pipeline = DamageDetectionPipeline()
    img = Image.new("RGB", (300, 300), color=(100, 100, 100))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    res = pipeline.detect_from_bytes(buf.getvalue())
    assert res.image_width == 300
    assert res.image_height == 300

    with pytest.raises(ValueError):
        pipeline.detect_from_bytes(b"invalid_non_image_garbage_bytes")
