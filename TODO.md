# 📋 TODO & Master Plan — repairlens-snapdragon

> **Project**: RepairLens — AI-Powered Device Diagnostics on Snapdragon NPU
> **Stack**: Python, Snapdragon, TensorRT / SNPE, Edge AI
> **Status**: 🟡 In Progress (~45%)
> **Last Updated**: 2026-10-30

## 🏗️ Architecture
\\\
repairlens-snapdragon/
├── ai/               # Model files & inference engine
├── app/              # Main application logic
├── benchmarks/       # NPU performance benchmarks
├── diagnostics/      # Hardware diagnostic modules
├── docs/             # Documentation
├── knowledge/        # Domain knowledge base
├── presentation/     # Demo materials
├── requirements.txt  # Python dependencies
├── scripts/          # Setup & utility scripts
└── tests/            # Test suite
\\\

## ✅ Completed
- [x] Project scaffolding
- [x] Snapdragon NPU environment setup docs
- [x] Benchmarks infrastructure
- [x] Diagnostics module structure

## 🔧 In Progress
- [ ] Image-based damage detection model
- [ ] Component identification classifier
- [ ] Repair cost estimation engine

## 🚀 Roadmap
### Phase 1 — Core AI Models (Nov 2026)
- [ ] Train damage detection model (YOLO-based)
- [ ] Optimize model for Snapdragon NPU (SNPE conversion)
- [ ] Component classification (screen, battery, camera, etc.)
- [ ] Severity scoring (minor/moderate/severe)

### Phase 2 — Diagnostics Engine (Nov–Dec 2026)
- [ ] Battery health diagnostics
- [ ] Screen pixel defect detection
- [ ] Camera lens scratch analysis
- [ ] Water damage indicator detection

### Phase 3 — Application Layer (Dec 2026)
- [ ] Mobile UI (React Native or Flutter)
- [ ] Real-time camera inference pipeline
- [ ] Repair shop locator integration
- [ ] Cost estimation database

### Phase 4 — Edge Optimization (Jan 2027)
- [ ] TensorRT INT8 quantization
- [ ] Benchmark vs CPU baseline
- [ ] Power consumption analysis
- [ ] Offline mode (no internet required)

## 🐛 Known Issues
- [ ] SNPE SDK version compatibility documentation missing
- [ ] No CI pipeline configured

## 📎 References
- [Qualcomm AI Hub](https://aihub.qualcomm.com)
- [SNPE SDK](https://developer.qualcomm.com/software/qualcomm-neural-processing-sdk)