/* RepairLens 3D Exploded Hardware Wireframe HUD (Three.js / WebGL) */
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const SUBSYSTEM_META = {
  display: {
    name: "OLED Display & Digitizer",
    spec: "6.7\" LTPO AMOLED · 120Hz · Gorilla Armor",
    detail: "Monitors dead/stuck pixels, touch matrix jitter, and surface fracture vectors.",
    yBase: 1.05,
    yExplode: 2.35,
  },
  camera: {
    name: "Optical Camera Array",
    spec: "50MP OIS + Periscope · Sapphire Glass",
    detail: "Inspected for micro-abrasions, lens coating haze, and OIS alignment.",
    yBase: 0.62,
    yExplode: 1.48,
  },
  npu: {
    name: "Snapdragon Hexagon HTP NPU",
    spec: "Qualcomm AI Engine · INT8/INT4 · 45+ TOPS",
    detail: "Runs local vision damage & telemetry kernels with sub-8ms quantized latency.",
    yBase: 0.14,
    yExplode: 0.42,
  },
  battery: {
    name: "Li-Ion Electrochemical Cell",
    spec: "5000 mAh · Dual-Cell · Thermal NTC",
    detail: "Tracks State-of-Health (SoH %), internal impedance, cycle count, and swelling.",
    yBase: -0.35,
    yExplode: -0.78,
  },
  chassis: {
    name: "CNC Frame & Vapor Chamber",
    spec: "Aerospace Aluminum · Copper Thermal Plate",
    detail: "Structural spine checked for chassis dents, frame bends, and thermal dissipation.",
    yBase: -0.82,
    yExplode: -1.85,
  },
};

function createHud3D() {
  const stage = document.getElementById("hud3d-stage");
  const inspectorTitle = document.getElementById("hud3d-sel-title");
  const inspectorSpec = document.getElementById("hud3d-sel-spec");
  const inspectorDetail = document.getElementById("hud3d-sel-detail");
  const explodeSlider = document.getElementById("hud3d-explode");
  const explodeVal = document.getElementById("hud3d-explode-val");
  const btnAuto = document.getElementById("hud3d-autorotate");
  const btnReset = document.getElementById("hud3d-reset");

  if (!stage) return null;

  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  let reducedMotion = reducedMotionQuery.matches;
  reducedMotionQuery.addEventListener?.("change", (e) => {
    reducedMotion = e.matches;
  });

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  } catch (err) {
    stage.innerHTML = `<div class="hud3d-fallback">WebGL unavailable (${err.message}). Telemetry remains active below.</div>`;
    return null;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(stage.clientWidth || 640, stage.clientHeight || 340);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  stage.innerHTML = "";
  stage.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(
    42,
    (stage.clientWidth || 640) / Math.max(1, stage.clientHeight || 340),
    0.1,
    100
  );
  camera.position.set(4.5, 2.7, 5.2);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.minDistance = 3.2;
  controls.maxDistance = 11.5;
  controls.target.set(0, 0.1, 0);

  // Studio rim & core lighting
  scene.add(new THREE.AmbientLight(0x90b4d8, 0.8));
  const keyLight = new THREE.DirectionalLight(0x3fb0ff, 2.1);
  keyLight.position.set(5, 8, 6);
  scene.add(keyLight);
  const rimLight = new THREE.DirectionalLight(0x2ea043, 1.3);
  rimLight.position.set(-6, -3, -5);
  scene.add(rimLight);
  const npuPoint = new THREE.PointLight(0x38bdf8, 2.4, 7);
  npuPoint.position.set(0, 0.3, 0);
  scene.add(npuPoint);

  // Subtle holographic reference grid
  const grid = new THREE.GridHelper(9, 18, 0x1f6feb, 0x1b2434);
  grid.position.y = -2.45;
  if (Array.isArray(grid.material)) {
    grid.material.forEach((m) => { m.opacity = 0.25; m.transparent = true; });
  } else {
    grid.material.opacity = 0.25;
    grid.material.transparent = true;
  }
  scene.add(grid);

  const assembly = new THREE.Group();
  scene.add(assembly);

  const layers = {};
  const pickTargets = [];

  function tagLayer(group, key) {
    group.userData.subsystem = key;
    group.traverse((child) => {
      child.userData.subsystem = key;
      if (child.isMesh) pickTargets.push(child);
    });
    layers[key] = group;
    assembly.add(group);
  }

  function addWireBox(group, w, h, d, color, fillColor, fillOpacity = 0.14) {
    const geo = new THREE.BoxGeometry(w, h, d);
    const mat = new THREE.MeshPhysicalMaterial({
      color: fillColor,
      transparent: true,
      opacity: fillOpacity,
      roughness: 0.25,
      metalness: 0.35,
    });
    const mesh = new THREE.Mesh(geo, mat);
    const edges = new THREE.EdgesGeometry(geo);
    const lineMat = new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.92 });
    const wire = new THREE.LineSegments(edges, lineMat);
    group.add(mesh);
    group.add(wire);
    return { mesh, wire, mat, lineMat };
  }

  // 1. OLED Display & Digitizer Layer
  const displayGroup = new THREE.Group();
  const displayParts = addWireBox(displayGroup, 2.2, 0.08, 4.1, 0x38bdf8, 0x0ea5e9, 0.16);
  const pixelGrid = new THREE.GridHelper(2.0, 10, 0x79c0ff, 0x1f6feb);
  pixelGrid.scale.set(1, 1, 1.9);
  pixelGrid.position.y = 0.045;
  pixelGrid.material.opacity = 0.32;
  pixelGrid.material.transparent = true;
  displayGroup.add(pixelGrid);
  // Crack overlay (hidden until visual damage reports screen defects)
  const crackGeo = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(-0.75, 0.055, -1.2),
    new THREE.Vector3(-0.1, 0.055, -0.35),
    new THREE.Vector3(0.55, 0.055, 0.6),
    new THREE.Vector3(-0.1, 0.055, -0.35),
    new THREE.Vector3(0.68, 0.055, -0.95),
  ]);
  const crackLines = new THREE.LineSegments(
    crackGeo,
    new THREE.LineBasicMaterial({ color: 0xf85149, transparent: true, opacity: 0 })
  );
  displayGroup.add(crackLines);
  tagLayer(displayGroup, "display");

  // 2. Optical Camera Array Layer
  const cameraGroup = new THREE.Group();
  addWireBox(cameraGroup, 0.95, 0.14, 1.15, 0xa855f7, 0x6d28d9, 0.18);
  cameraGroup.position.set(-0.48, 0, -1.25);
  for (let i = 0; i < 2; i++) {
    const lensRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.18, 0.032, 12, 28),
      new THREE.MeshStandardMaterial({ color: 0xc084fc, emissive: 0x581c87, metalness: 0.7, roughness: 0.2 })
    );
    lensRing.rotation.x = Math.PI / 2;
    lensRing.position.set(i === 0 ? -0.18 : 0.2, 0.09, i === 0 ? -0.22 : 0.22);
    cameraGroup.add(lensRing);
  }
  tagLayer(cameraGroup, "camera");

  // 3. Snapdragon Hexagon HTP NPU SoC Core
  const npuGroup = new THREE.Group();
  const pcbParts = addWireBox(npuGroup, 1.75, 0.07, 2.8, 0x2ea043, 0x166534, 0.22);
  const socParts = addWireBox(npuGroup, 0.68, 0.14, 0.68, 0x7ee787, 0x22d3ee, 0.45);
  socParts.mesh.position.y = 0.06;
  socParts.wire.position.y = 0.06;

  const ringMat1 = new THREE.MeshBasicMaterial({ color: 0x38bdf8, wireframe: true, transparent: true, opacity: 0.65 });
  const npuRing1 = new THREE.Mesh(new THREE.TorusGeometry(0.68, 0.02, 8, 42), ringMat1);
  npuRing1.rotation.x = Math.PI / 2;
  npuRing1.position.y = 0.12;
  npuGroup.add(npuRing1);

  const ringMat2 = new THREE.MeshBasicMaterial({ color: 0x7ee787, wireframe: true, transparent: true, opacity: 0.5 });
  const npuRing2 = new THREE.Mesh(new THREE.TorusGeometry(0.86, 0.015, 6, 36), ringMat2);
  npuRing2.rotation.x = Math.PI / 2;
  npuRing2.position.y = 0.12;
  npuGroup.add(npuRing2);
  tagLayer(npuGroup, "npu");

  // 4. Li-Ion Battery Pack Layer
  const batteryGroup = new THREE.Group();
  const batteryParts = addWireBox(batteryGroup, 1.55, 0.22, 2.55, 0x34d399, 0x059669, 0.28);
  batteryGroup.position.set(0.12, 0, 0.35);
  tagLayer(batteryGroup, "battery");

  // 5. CNC Aluminum Chassis & Thermal Vapor Chamber
  const chassisGroup = new THREE.Group();
  const chassisParts = addWireBox(chassisGroup, 2.34, 0.16, 4.24, 0x8b98a9, 0x334155, 0.22);
  const thermalPlate = addWireBox(chassisGroup, 1.45, 0.04, 2.9, 0xd29922, 0xb45309, 0.22);
  thermalPlate.mesh.position.y = 0.1;
  thermalPlate.wire.position.y = 0.1;
  tagLayer(chassisGroup, "chassis");

  // Orbiting NPU telemetry data particles
  const particleCount = 64;
  const pPos = new Float32Array(particleCount * 3);
  for (let i = 0; i < particleCount; i++) {
    const angle = (i / particleCount) * Math.PI * 2;
    const rad = 1.35 + (i % 5) * 0.22;
    pPos[i * 3] = Math.cos(angle) * rad;
    pPos[i * 3 + 1] = ((i % 7) - 3) * 0.35;
    pPos[i * 3 + 2] = Math.sin(angle) * rad * 1.35;
  }
  const particleGeo = new THREE.BufferGeometry();
  particleGeo.setAttribute("position", new THREE.BufferAttribute(pPos, 3));
  const particleMat = new THREE.PointsMaterial({ color: 0x79c0ff, size: 0.055, transparent: true, opacity: 0.78 });
  const particles = new THREE.Points(particleGeo, particleMat);
  assembly.add(particles);

  let explodeFactor = 0.72;
  let autoRotate = !reducedMotion;
  let selectedKey = "npu";
  let burstSpeed = 1.0;

  function setExplode(val) {
    explodeFactor = Math.max(0, Math.min(1, val));
    if (explodeSlider) explodeSlider.value = String(Math.round(explodeFactor * 100));
    if (explodeVal) explodeVal.textContent = `${Math.round(explodeFactor * 100)}%`;
  }

  function selectSubsystem(key) {
    if (!SUBSYSTEM_META[key]) return;
    selectedKey = key;
    const meta = SUBSYSTEM_META[key];
    if (inspectorTitle) inspectorTitle.textContent = meta.name;
    if (inspectorSpec) inspectorSpec.textContent = meta.spec;
    if (inspectorDetail) inspectorDetail.textContent = meta.detail;
    document.querySelectorAll("[data-hud-layer]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.hudLayer === key);
    });
    Object.entries(layers).forEach(([k, grp]) => {
      const isSel = k === key;
      grp.traverse((child) => {
        if (child.isLineSegments && child.material && child !== crackLines) {
          child.material.opacity = isSel ? 1.0 : 0.45;
        }
      });
    });
  }

  // Apply device proportions smoothly when user switches device type
  function setDeviceProfile(deviceId) {
    const scaleMap = {
      smartphone: [1.0, 1.0, 1.0],
      laptop: [1.55, 0.85, 0.92],
      monitor: [1.75, 0.75, 0.68],
      router: [1.25, 1.15, 0.72],
      printer: [1.45, 1.25, 0.95],
    };
    const [sx, sy, sz] = scaleMap[deviceId] || scaleMap.smartphone;
    assembly.scale.set(sx, sy, sz);
  }

  function updateTelemetry(payload = {}) {
    if (payload.batteryPct !== undefined) {
      const pct = Number(payload.batteryPct);
      const col = pct >= 80 ? 0x34d399 : pct >= 60 ? 0xd29922 : 0xf85149;
      batteryParts.mat.color.setHex(col);
      batteryParts.lineMat.color.setHex(col);
    }
    if (payload.maxTempC !== undefined) {
      const t = Number(payload.maxTempC);
      const col = t >= 75 ? 0xf85149 : t >= 58 ? 0xd29922 : 0x38bdf8;
      thermalPlate.mat.color.setHex(col);
      thermalPlate.lineMat.color.setHex(col);
    }
    if (payload.damageSeverity) {
      const severe = ["MODERATE", "SEVERE", "CRITICAL"].includes(payload.damageSeverity);
      crackLines.material.opacity = severe ? 0.95 : 0.0;
      displayParts.lineMat.color.setHex(severe ? 0xf85149 : 0x38bdf8);
    }
    if (payload.npuBurst) {
      burstSpeed = 3.2;
      setTimeout(() => { burstSpeed = 1.0; }, 2200);
    }
  }

  // Controls binding
  if (explodeSlider) {
    explodeSlider.addEventListener("input", (e) => setExplode(Number(e.target.value) / 100));
  }
  if (btnAuto) {
    btnAuto.textContent = autoRotate ? "Pause Orbit" : "Auto Orbit";
    btnAuto.addEventListener("click", () => {
      autoRotate = !autoRotate;
      btnAuto.textContent = autoRotate ? "Pause Orbit" : "Auto Orbit";
    });
  }
  if (btnReset) {
    btnReset.addEventListener("click", () => {
      camera.position.set(4.5, 2.7, 5.2);
      controls.target.set(0, 0.1, 0);
      setExplode(0.72);
      selectSubsystem("npu");
    });
  }
  document.querySelectorAll("[data-hud-layer]").forEach((btn) => {
    btn.addEventListener("click", () => selectSubsystem(btn.dataset.hudLayer));
  });

  // Pointer picking (Raycasting)
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  renderer.domElement.addEventListener("pointerdown", (ev) => {
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(pickTargets, false);
    if (hits.length > 0 && hits[0].object.userData.subsystem) {
      selectSubsystem(hits[0].object.userData.subsystem);
    }
  });

  const resizeObserver = new ResizeObserver(() => {
    const w = stage.clientWidth || 320;
    const h = stage.clientHeight || 300;
    camera.aspect = w / Math.max(1, h);
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  });
  resizeObserver.observe(stage);

  setExplode(explodeFactor);
  selectSubsystem("npu");

  let lastTime = performance.now();
  function animate(now) {
    requestAnimationFrame(animate);
    const dt = Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;

    // Smoothly interpolate vertical exploded positions
    Object.entries(layers).forEach(([key, grp]) => {
      const meta = SUBSYSTEM_META[key];
      const targetY = meta.yBase + (meta.yExplode - meta.yBase) * explodeFactor;
      grp.position.y += (targetY - grp.position.y) * (reducedMotion ? 1 : 0.12);
    });

    if (!reducedMotion) {
      if (autoRotate) assembly.rotation.y += dt * 0.28;
      npuRing1.rotation.z += dt * 1.4 * burstSpeed;
      npuRing2.rotation.z -= dt * 0.95 * burstSpeed;
      particles.rotation.y -= dt * 0.18 * burstSpeed;
      npuPoint.intensity = 2.1 + Math.sin(now * 0.004 * burstSpeed) * 0.45;
    }

    controls.update();
    renderer.render(scene, camera);
  }
  requestAnimationFrame(animate);

  return { selectSubsystem, setDeviceProfile, setExplode, updateTelemetry };
}

window.repairLensHud3D = createHud3D();
