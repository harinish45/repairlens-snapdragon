<div align="center">

# 🔧 RepairLens

**AI-Powered Device Repair Assistant on Snapdragon NPU**

[![CI](https://github.com/harinish45/repairlens-snapdragon/actions/workflows/ci.yml/badge.svg)](https://github.com/harinish45/repairlens-snapdragon/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live_Demo-Vercel-000000?logo=vercel&logoColor=white)](https://repairlens-snapdragon.vercel.app)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://python.org)
[![Snapdragon](https://img.shields.io/badge/Snapdragon-NPU-FF0000?logo=qualcomm&logoColor=white)](https://developer.qualcomm.com)

> *Offline-first & cloud-ready multimodal repair assistant: SEEs the device, HEARs the complaint, DIAGNOSES faults, GUIDES repair step-by-step*

[🌐 Live Deployment](https://repairlens-snapdragon.vercel.app) · [📋 TODO](TODO.md) · [📊 Benchmarks](benchmarks/) · [📚 Docs](docs/)

</div>

---

## 🏗️ System Architecture

```mermaid
graph TB
    subgraph Input["📱 Input Sources"]
        Camera["📷 Camera\n(Visual damage)"]
        Mic["🎤 Microphone\n(Verbal complaint)"]
        Manual["⌨️ Manual\n(Text input)"]
    end

    subgraph AI["🤖 AI Pipeline (Snapdragon NPU)"]
        Vision["👁️ Vision Model\n(YOLO + SNPE)"]
        Speech["🗣️ Speech Model\n(Whisper NPU)"]
        Diagnose["🔬 Diagnosis Engine\n(LLM + Knowledge Base)"]
        Guide["📋 Repair Guide\nGenerator"]
    end

    subgraph Knowledge["📚 Knowledge Base"]
        DeviceDB["📱 Device Database\n(Parts + Schematics)"]
        FaultDB["⚠️ Fault Database\n(Known issues)"]
        RepairDB["🔧 Repair Database\n(Step procedures)"]
    end

    subgraph Output["📤 Output"]
        Steps["📋 Step-by-Step\nRepair Guide"]
        Parts["🛒 Required Parts\nList"]
        Cost["💰 Cost\nEstimate"]
    end

    Camera --> Vision
    Mic --> Speech
    Manual --> Diagnose
    Vision --> Diagnose
    Speech --> Diagnose
    Diagnose <--> DeviceDB
    Diagnose <--> FaultDB
    Diagnose --> Guide
    Guide <--> RepairDB
    Guide --> Steps
    Guide --> Parts
    Guide --> Cost
```

---

## ⚡ NPU Performance

```mermaid
xychart-beta
    title "CPU vs Snapdragon NPU Inference Time (ms)"
    x-axis [Vision Model, Speech Model, Diagnosis]
    y-axis "Time (ms)" 0 --> 500
    bar [380, 290, 450]
    bar [45, 32, 120]
```

---

## 🚀 Quick Start

**Live Web App (Vercel Serverless + Simulated Snapdragon NPU + BYOK):** [https://repairlens-snapdragon.vercel.app](https://repairlens-snapdragon.vercel.app)

Features an interactive **3D Exploded Hardware Wireframe HUD** (Three.js / WebGL), synthetic frame & LED test triggers, hardware diagnostics suite, cost decision matrix, and optional BYOK Gemini/OpenAI reasoning with deterministic template fallback.

### Run Locally
```bash
git clone https://github.com/harinish45/repairlens-snapdragon.git
cd repairlens-snapdragon
pip install -r requirements.txt          # Core FastAPI + CV + reporting stack (or requirements-local.txt for Whisper ASR + ONNX)
uvicorn app.main:app --reload
```

---

## 📁 Structure

```
repairlens-snapdragon/
├── 🤖  ai/           # Models + inference engine
├── 📱  app/          # Main application
├── 📊  benchmarks/   # NPU performance benchmarks
├── 🔍  diagnostics/  # Fault detection modules
├── 📚  knowledge/    # Device/repair knowledge base
├── 🧪  tests/        # Test suite
└── 📜  docs/         # Documentation
```

---

<div align="center">
<a href="https://developer.qualcomm.com">Qualcomm AI Hub</a> · <a href="LICENSE">MIT License</a> · Built by harinish45
</div>