import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const rawPoints = JSON.parse(document.getElementById("pc-data").textContent || "[]");
const totalCount = rawPoints.length;

const canvas = document.getElementById("pc-canvas");
const brushRing = document.getElementById("brush-ring");
const statsEl = document.getElementById("pc-stats");
const toastEl = document.getElementById("pc-toast");
const btnBrushMode = document.getElementById("btn-brush-mode");
const brushSlider = document.getElementById("brush-size");
const brushValEl = document.getElementById("brush-size-val");
const btnDelete = document.getElementById("btn-delete");
const btnPaint = document.getElementById("btn-paint");
const paintColorInput = document.getElementById("paint-color");
const btnEyedropper = document.getElementById("btn-eyedropper");
const btnClear = document.getElementById("btn-clear");
const btnUndo = document.getElementById("btn-undo");
const btnReset = document.getElementById("btn-reset");
const btnCancel = document.getElementById("btn-cancel");
const btnRegen = document.getElementById("btn-regen");

const deleted = new Uint8Array(totalCount);
const selected = new Uint8Array(totalCount);
const origColors = new Float32Array(totalCount * 3);
const pointColors = new Float32Array(totalCount * 3);
for (let i = 0; i < totalCount; i++) {
  origColors[i * 3] = rawPoints[i][3];
  origColors[i * 3 + 1] = rawPoints[i][4];
  origColors[i * 3 + 2] = rawPoints[i][5];
}
pointColors.set(origColors);

const undoStack = [];
const MAX_UNDO = 30;

let brushMode = false;
let eyedropperMode = false;
let isBrushing = false;
let brushRadius = Number(brushSlider.value) || 36;
let toastTimer = null;

// #RRGGBB 색상 코드를 0~1 범위 RGB 배열로 바꿉니다.
function hexToRgb01(hex) {
  const clean = (hex || "#e8c84a").replace("#", "");
  const n = parseInt(clean, 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
}

// 0~1 범위 RGB 값을 #RRGGBB 색상 코드로 바꿉니다.
function rgb01ToHex(r, g, b) {
  // 0~1 값을 두 자리 16진수 문자열로 바꿉니다
  const to2 = (v) => Math.max(0, Math.min(255, Math.round(v * 255))).toString(16).padStart(2, "0");
  return `#${to2(r)}${to2(g)}${to2(b)}`;
}

// 화면 하단에 짧은 안내 메시지를 잠깐 보여줍니다.
function showToast(msg) {
  toastEl.textContent = msg;
  toastEl.classList.add("show");
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2200);
}

// --- Three.js 장면 ---
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(36, 1, 0.05, 50);
camera.position.set(0, 0.35, 3.2);

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.minDistance = 0.8;
controls.maxDistance = 8.0;
controls.target.set(0, 0, 0);

// 공간 방향을 가늠할 수 있도록 은은한 받침대 링을 표시합니다.
const ringGeo = new THREE.RingGeometry(0.88, 0.91, 64);
const ringMat = new THREE.MeshBasicMaterial({
  color: 0xb89b5e,
  opacity: 0.32,
  transparent: true,
  side: THREE.DoubleSide,
});
const floorRing = new THREE.Mesh(ringGeo, ringMat);
floorRing.rotation.x = -Math.PI / 2;
floorRing.position.y = -0.92;
scene.add(floorRing);

// 점이 또렷한 원형으로 보이도록 스프라이트 텍스처를 만듭니다.
function makeDiscTexture() {
  const c = document.createElement("canvas");
  c.width = 64;
  c.height = 64;
  const ctx = c.getContext("2d");
  ctx.clearRect(0, 0, 64, 64);
  ctx.beginPath();
  ctx.arc(32, 32, 27, 0, Math.PI * 2);
  ctx.fillStyle = "#FFFFFF";
  ctx.fill();
  ctx.lineWidth = 3;
  ctx.strokeStyle = "rgba(0,0,0,0.18)";
  ctx.stroke();
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const positions = new Float32Array(totalCount * 3);
const colors = new Float32Array(totalCount * 3);
const visibleToOrig = new Int32Array(totalCount);
let visibleCount = 0;

const geometry = new THREE.BufferGeometry();
const posAttr = new THREE.BufferAttribute(positions, 3);
const colAttr = new THREE.BufferAttribute(colors, 3);
geometry.setAttribute("position", posAttr);
geometry.setAttribute("color", colAttr);

const material = new THREE.PointsMaterial({
  size: 0.09,
  sizeAttenuation: true,
  vertexColors: true,
  map: makeDiscTexture(),
  alphaTest: 0.35,
  transparent: false,
});

const pointsMesh = new THREE.Points(geometry, material);
scene.add(pointsMesh);

// 남아 있는 점과 선택 상태(빨간색)를 반영해 점 구름 버퍼를 다시 만듭니다.
function rebuildGeometry() {
  let k = 0;
  let selCount = 0;
  for (let i = 0; i < totalCount; i++) {
    if (deleted[i]) continue;
    const p = rawPoints[i];
    positions[k * 3] = p[0];
    positions[k * 3 + 1] = p[1];
    positions[k * 3 + 2] = p[2];

    if (selected[i]) {
      colors[k * 3] = 0.92;
      colors[k * 3 + 1] = 0.14;
      colors[k * 3 + 2] = 0.28;
      selCount++;
    } else {
      colors[k * 3] = pointColors[i * 3];
      colors[k * 3 + 1] = pointColors[i * 3 + 1];
      colors[k * 3 + 2] = pointColors[i * 3 + 2];
    }
    visibleToOrig[k] = i;
    k++;
  }
  visibleCount = k;
  geometry.setDrawRange(0, visibleCount);
  posAttr.needsUpdate = true;
  colAttr.needsUpdate = true;

  let colorEdited = false;
  for (let i = 0; i < pointColors.length; i++) {
    if (Math.abs(pointColors[i] - origColors[i]) > 1e-4) {
      colorEdited = true;
      break;
    }
  }

  const delCount = totalCount - visibleCount;
  statsEl.textContent =
    selCount > 0
      ? `POINT CLOUD · ${visibleCount} / ${totalCount} 점 남음 · 선택 ${selCount}점`
      : `POINT CLOUD · ${visibleCount} / ${totalCount} 점 남음`;

  btnDelete.disabled = selCount === 0;
  btnPaint.disabled = selCount === 0;
  btnClear.disabled = selCount === 0;
  btnUndo.disabled = undoStack.length === 0;
  btnReset.disabled = delCount === 0 && !colorEdited;
}

// 현재 삭제 · 색상 상태를 되돌리기 기록에 저장합니다.
function pushUndo() {
  undoStack.push({ deleted: deleted.slice(), colors: pointColors.slice() });
  if (undoStack.length > MAX_UNDO) undoStack.shift();
}

// 선택한 점을 지우고 선택을 해제합니다.
function deleteSelected() {
  let any = false;
  for (let i = 0; i < totalCount; i++) {
    if (selected[i] && !deleted[i]) {
      any = true;
      break;
    }
  }
  if (!any) return;
  pushUndo();
  for (let i = 0; i < totalCount; i++) {
    if (selected[i]) {
      deleted[i] = 1;
      selected[i] = 0;
    }
  }
  rebuildGeometry();
}

// 선택한 점을 현재 붓 색상으로 칠합니다.
function paintSelected() {
  let any = false;
  for (let i = 0; i < totalCount; i++) {
    if (selected[i] && !deleted[i]) {
      any = true;
      break;
    }
  }
  if (!any) return;
  const [r, g, b] = hexToRgb01(paintColorInput.value);
  pushUndo();
  for (let i = 0; i < totalCount; i++) {
    if (selected[i] && !deleted[i]) {
      pointColors[i * 3] = r;
      pointColors[i * 3 + 1] = g;
      pointColors[i * 3 + 2] = b;
      selected[i] = 0;
    }
  }
  rebuildGeometry();
  showToast(`선택한 점에 ${paintColorInput.value.toUpperCase()} 색상을 적용했습니다.`);
}

// 점을 지우지 않고 선택만 해제합니다.
function clearSelection() {
  selected.fill(0);
  rebuildGeometry();
}

// 마지막 삭제 · 색칠 작업을 되돌립니다.
function undoDelete() {
  if (undoStack.length === 0) return;
  const prev = undoStack.pop();
  deleted.set(prev.deleted);
  pointColors.set(prev.colors);
  selected.fill(0);
  rebuildGeometry();
}

// 모든 편집을 취소하고 처음 점 구름으로 되돌립니다.
function resetAll() {
  pushUndo();
  deleted.fill(0);
  pointColors.set(origColors);
  selected.fill(0);
  rebuildGeometry();
}

// --- 브러시 선택 (화면 좌표 기준 원형 브러시) ---
const projVec = new THREE.Vector3();

// 마우스 위치에 원형 브러시 표시를 옮기거나 숨깁니다.
function updateBrushRing(clientX, clientY, visible) {
  if (!visible) {
    brushRing.style.display = "none";
    return;
  }
  const rect = canvas.getBoundingClientRect();
  brushRing.style.display = "block";
  brushRing.style.left = `${clientX - rect.left}px`;
  brushRing.style.top = `${clientY - rect.top}px`;
  brushRing.style.width = `${brushRadius * 2}px`;
  brushRing.style.height = `${brushRadius * 2}px`;
}

// 브러시 원 안에 화면상으로 들어오는 점들을 선택합니다.
function paintSelectAt(clientX, clientY) {
  const rect = canvas.getBoundingClientRect();
  const mx = clientX - rect.left;
  const my = clientY - rect.top;
  const r2 = brushRadius * brushRadius;
  let changed = false;

  camera.updateMatrixWorld();
  for (let k = 0; k < visibleCount; k++) {
    const origIdx = visibleToOrig[k];
    if (selected[origIdx]) continue;
    const p = rawPoints[origIdx];
    projVec.set(p[0], p[1], p[2]).project(camera);
    if (projVec.z < -1 || projVec.z > 1) continue;
    const sx = (projVec.x * 0.5 + 0.5) * rect.width;
    const sy = (-projVec.y * 0.5 + 0.5) * rect.height;
    const dx = sx - mx;
    const dy = sy - my;
    if (dx * dx + dy * dy <= r2) {
      selected[origIdx] = 1;
      changed = true;
    }
  }
  if (changed) rebuildGeometry();
}

// 스포이드: 클릭한 위치와 가장 가까운 점의 색을 붓 색상으로 가져옵니다.
function pickColorAt(clientX, clientY) {
  const rect = canvas.getBoundingClientRect();
  const mx = clientX - rect.left;
  const my = clientY - rect.top;
  let bestIdx = -1;
  let bestScore = Infinity;

  camera.updateMatrixWorld();
  for (let k = 0; k < visibleCount; k++) {
    const origIdx = visibleToOrig[k];
    const p = rawPoints[origIdx];
    projVec.set(p[0], p[1], p[2]).project(camera);
    if (projVec.z < -1 || projVec.z > 1) continue;
    const sx = (projVec.x * 0.5 + 0.5) * rect.width;
    const sy = (-projVec.y * 0.5 + 0.5) * rect.height;
    const d2 = (sx - mx) * (sx - mx) + (sy - my) * (sy - my);
    if (d2 <= 32 * 32) {
      // 화면에서 가장 가까운 점을 우선 선택하고, 거리가 같으면 카메라에 더 가까운 점을 고릅니다.
      const score = d2 + (projVec.z + 1) * 40;
      if (score < bestScore) {
        bestScore = score;
        bestIdx = origIdx;
      }
    }
  }
  if (bestIdx >= 0) {
    const hex = rgb01ToHex(
      pointColors[bestIdx * 3],
      pointColors[bestIdx * 3 + 1],
      pointColors[bestIdx * 3 + 2]
    );
    paintColorInput.value = hex;
    showToast(`색상 추출 완료 (${hex.toUpperCase()})`);
  } else {
    showToast("근처에 점이 없습니다. 점 위를 클릭해 주세요.");
  }
  eyedropperMode = false;
  btnEyedropper.classList.remove("active");
  canvas.classList.remove("picking");
}

canvas.addEventListener("pointerdown", (e) => {
  if (e.button === 0 && eyedropperMode) {
    e.preventDefault();
    pickColorAt(e.clientX, e.clientY);
    return;
  }
  if (e.button === 0 && (e.shiftKey || brushMode)) {
    isBrushing = true;
    controls.enabled = false;
    canvas.classList.add("brushing");
    updateBrushRing(e.clientX, e.clientY, true);
    paintSelectAt(e.clientX, e.clientY);
  }
});

window.addEventListener("pointermove", (e) => {
  if (isBrushing) {
    updateBrushRing(e.clientX, e.clientY, true);
    paintSelectAt(e.clientX, e.clientY);
  } else if (brushMode || e.shiftKey) {
    const rect = canvas.getBoundingClientRect();
    const inside =
      e.clientX >= rect.left &&
      e.clientX <= rect.right &&
      e.clientY >= rect.top &&
      e.clientY <= rect.bottom;
    updateBrushRing(e.clientX, e.clientY, inside);
    canvas.classList.toggle("brushing", inside);
  } else {
    updateBrushRing(0, 0, false);
    canvas.classList.remove("brushing");
  }
});

window.addEventListener("pointerup", () => {
  if (isBrushing) {
    isBrushing = false;
    controls.enabled = true;
    if (!brushMode) {
      updateBrushRing(0, 0, false);
      canvas.classList.remove("brushing");
    }
  }
});

window.addEventListener("keydown", (e) => {
  if (e.key === "Delete" || e.key === "Backspace") {
    e.preventDefault();
    deleteSelected();
  } else if (e.key === "Escape") {
    clearSelection();
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
    e.preventDefault();
    undoDelete();
  }
});

// --- 도구 모음 조작 ---
btnBrushMode.addEventListener("click", () => {
  brushMode = !brushMode;
  if (brushMode && eyedropperMode) {
    eyedropperMode = false;
    btnEyedropper.classList.remove("active");
    canvas.classList.remove("picking");
  }
  btnBrushMode.classList.toggle("active", brushMode);
  canvas.classList.toggle("brushing", brushMode);
  if (!brushMode) updateBrushRing(0, 0, false);
});

btnEyedropper.addEventListener("click", () => {
  eyedropperMode = !eyedropperMode;
  if (eyedropperMode && brushMode) {
    brushMode = false;
    btnBrushMode.classList.remove("active");
    canvas.classList.remove("brushing");
    updateBrushRing(0, 0, false);
  }
  btnEyedropper.classList.toggle("active", eyedropperMode);
  canvas.classList.toggle("picking", eyedropperMode);
  if (eyedropperMode) showToast("원하는 색상의 점을 클릭해 색을 추출하세요.");
});

brushSlider.addEventListener("input", () => {
  brushRadius = Number(brushSlider.value) || 36;
  brushValEl.textContent = `${brushRadius}px`;
});

btnDelete.addEventListener("click", deleteSelected);
btnPaint.addEventListener("click", paintSelected);
btnClear.addEventListener("click", clearSelection);
btnUndo.addEventListener("click", undoDelete);
btnReset.addEventListener("click", resetAll);

btnCancel.addEventListener("click", () => {
  window.parent.postMessage({ type: "cubepop-pc-cancel" }, "*");
});

btnRegen.addEventListener("click", () => {
  const keep = [];
  const colorsOut = [];
  for (let i = 0; i < totalCount; i++) {
    if (!deleted[i]) {
      keep.push(i);
      colorsOut.push([
        Number(pointColors[i * 3].toFixed(4)),
        Number(pointColors[i * 3 + 1].toFixed(4)),
        Number(pointColors[i * 3 + 2].toFixed(4)),
      ]);
    }
  }
  if (keep.length < 16) {
    showToast("최소 16개 이상의 점이 남아야 재생성할 수 있습니다.");
    return;
  }
  btnRegen.disabled = true;
  btnRegen.textContent = "재생성 중...";
  window.parent.postMessage({ type: "cubepop-pc-regen", keep, colors: colorsOut }, "*");
});

// --- 크기 변경 및 렌더링 루프 ---
function resize() {
  const w = canvas.clientWidth || window.innerWidth;
  const h = canvas.clientHeight || window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / Math.max(h, 1);
  camera.updateProjectionMatrix();
}

window.addEventListener("resize", resize);
resize();
rebuildGeometry();

// 매 프레임 컨트롤을 갱신하고 점 구름을 그립니다.
function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}
animate();
