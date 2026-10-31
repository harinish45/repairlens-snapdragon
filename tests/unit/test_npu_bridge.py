"""Unit tests for Snapdragon NPU / Qualcomm AI Engine inference bridge."""
import numpy as np
import pytest

from ai.npu.bridge import (
    InferenceTelemetry,
    NPUExecutionProvider,
    NPUInferenceError,
    NPUModelSpec,
    PowerProfile,
    PrecisionMode,
    SnapdragonNPUBridge,
    SnapdragonSoCModel,
    get_npu_bridge,
)


def test_bridge_singleton():
    b1 = get_npu_bridge()
    b2 = get_npu_bridge()
    assert b1 is b2
    assert b1.active_provider in (
        NPUExecutionProvider.SIMULATED_HEXAGON_NPU,
        NPUExecutionProvider.QNN_HTP,
        NPUExecutionProvider.ONNX_CPU,
    )


def test_model_registration():
    bridge = SnapdragonNPUBridge(soc_model=SnapdragonSoCModel.SNAPDRAGON_8_GEN_3)
    spec = NPUModelSpec(
        model_id="test_unit_model",
        name="Test Unit Model",
        task="unit_test",
        input_shape=(1, 3, 32, 32),
        precision=PrecisionMode.INT8,
        weights_size_mb=10.0,
    )
    bridge.register_model(spec)
    retrieved = bridge.get_model("test_unit_model")
    assert retrieved is not None
    assert retrieved.name == "Test Unit Model"
    assert retrieved.precision is PrecisionMode.INT8

    with pytest.raises(NPUInferenceError):
        bridge.register_model(
            NPUModelSpec(
                model_id="",
                name="Invalid",
                task="none",
                input_shape=(1,),
            )
        )


def test_quantization():
    bridge = SnapdragonNPUBridge()
    tensor = np.array([-1.5, 0.0, 1.2, 3.4], dtype=np.float32)
    q = bridge.quantize_input(tensor, PrecisionMode.INT8)
    assert q.shape == tensor.shape
    # INT8 quantization should preserve relative order
    assert q[0] < q[1] < q[2] < q[3]


def test_inference_and_telemetry():
    bridge = SnapdragonNPUBridge(power_profile=PowerProfile.BURST)
    spec = NPUModelSpec(
        model_id="yolo_damage_test",
        name="Damage YOLO",
        task="damage_detection",
        input_shape=(1, 3, 64, 64),
        weights_size_mb=15.0,
    )
    bridge.register_model(spec)
    data = np.random.randn(1, 3, 64, 64).astype(np.float32)
    output, tel = bridge.run_inference("yolo_damage_test", data)

    assert isinstance(output, np.ndarray)
    assert output.ndim == 1
    assert isinstance(tel, InferenceTelemetry)
    assert tel.latency_ms > 0
    assert tel.power_mw > 0
    assert tel.tops_achieved >= 0
    assert tel.energy_mj >= 0
    assert 0.0 <= tel.npu_utilization_pct <= 100.0


def test_benchmark_model():
    bridge = SnapdragonNPUBridge()
    spec = NPUModelSpec(
        model_id="bench_test_model",
        name="Benchmark Model",
        task="benchmarking",
        input_shape=(1, 4),
    )
    bridge.register_model(spec)
    res = bridge.benchmark_model("bench_test_model", runs=5)
    assert res["model_id"] == "bench_test_model"
    assert res["runs"] == 5
    assert res["p50_ms"] > 0
    assert res["p95_ms"] >= res["p50_ms"]
    assert "telemetry" in res
