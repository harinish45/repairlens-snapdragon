# 📋 TODO & Master Plan — repairlens-snapdragon

> **Project**: RepairLens — AI-Powered Device Diagnostics on Snapdragon NPU
> **Stack**: Python, Snapdragon, Qualcomm AI Engine / QNN, Edge AI
> **Status**: 🟢 Core Implementation Complete (~95%)
> **Last Updated**: 2026-10-31

## 🏗️ Architecture
```
repairlens-snapdragon/
├── ai/
│   ├── npu/          # Snapdragon NPU / Qualcomm AI Engine bridge & telemetry
│   ├── vision/       # Indicator LED analysis & visual damage detection
│   ├── speech/       # On-device Whisper ASR
│   ├── reasoning/    # Local LLM / template fallback reasoner
│   └── embeddings/   # BM25 in-process retrieval
├── app/              # FastAPI server & responsive technician UI
├── benchmarks/       # Hardware-honest benchmark harness
├── diagnostics/
│   ├── hardware/     # Battery, display, touch matrix & thermal diagnostics
│   ├── cost/         # Parts catalog, labor rates & repair vs replace matrix
│   ├── reporting/    # Diagnostic audit reports (JSON, HTML & PDF)
│   ├── rules/        # Deterministic hypothesis ranking
│   ├── safety/       # Safety gate defense in depth
│   └── state_machine/# Deterministic diagnostic state machine
├── knowledge/        # Device domain schemas & repair rules
├── presentation/     # Demo materials & pitch deck
├── requirements.txt  # Pinned Python dependencies
├── scripts/          # Setup & test scripts
└── tests/            # Unit & integration test suite (88 tests passing)
```

## ✅ Completed
- [x] Project scaffolding & hardware profile autodetection
- [x] Snapdragon NPU / Qualcomm AI Engine inference bridge (`ai/npu/`)
- [x] Visual damage detection pipeline (`ai/vision/damage_detector.py`)
  - [x] Screen cracks (hairline, spiderweb, shatter) with bounding boxes
  - [x] Chassis dents, scratches, and frame deformities
  - [x] Camera lens scratch and coating abrasion analysis
  - [x] Confidence scoring & severity classification (COSMETIC → CRITICAL)
- [x] Hardware component diagnostics engine (`diagnostics/hardware/`)
  - [x] Battery electrochemical health (SoH %, impedance, cycle count, swelling risk)
  - [x] Display panel defect detector (dead/stuck pixels, backlight bleed, burn-in)
  - [x] Capacitive touch grid matrix test (dead zones, latency jitter, ghost input)
  - [x] Thermal sensor telemetry (NPU, CPU, GPU, battery thermals & throttling)
- [x] Repair cost estimation engine (`diagnostics/cost/`)
  - [x] Comprehensive multi-device parts catalog (OEM & aftermarket)
  - [x] Multi-tier technician labor calculations
  - [x] Regional currency converter (USD, EUR, GBP, INR, JPY, CAD, AUD)
  - [x] Repair vs Replace economic decision matrix with carbon savings calculation
- [x] Offline diagnostic mode & exportable audit reports (`diagnostics/reporting/`)
  - [x] Cryptographic SHA-256 digital integrity verification
  - [x] Machine-readable structured JSON export
  - [x] Clean standalone HTML summary with `@media print` support
  - [x] Binary PDF generation using ReportLab
- [x] FastAPI REST API endpoints for all diagnostic engines
- [x] Technician UI updates for damage inspection, hardware health, and audit export
- [x] Comprehensive test suite with 88 passing unit and integration tests

## 🔧 Ongoing Enhancements
- [ ] Direct Hexagon HTP binary runtime compilation for custom SNPE DSP models
- [ ] Mobile native client wrapper (React Native / Flutter)
- [ ] Multi-angle 3D mesh chassis reconstruction

## 📎 References
- [Qualcomm AI Hub](https://aihub.qualcomm.com)
- [Qualcomm Neural Processing SDK](https://developer.qualcomm.com/software/qualcomm-neural-processing-sdk)
