// CubePop 패키징 부티크 — 도구 모음 동작, 크기 조정 및 렌더링 루프
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

buildProduct();

document.getElementById('btn-front').addEventListener('click', () => {
  camera.position.copy(frontCamPos);
  controls.update();
});

document.getElementById('btn-angle').addEventListener('click', () => {
  camera.position.copy(defaultCamPos);
  controls.update();
});

document.getElementById('btn-reset').addEventListener('click', () => {
  camera.position.copy(defaultCamPos);
  controls.update();
});

document.getElementById('btn-glb').addEventListener('click', () => {
  const exporter = new GLTFExporter();
  exporter.parse(
    productGroup,
    (result) => {
      const blob = new Blob([result], { type: 'model/gltf-binary' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.download = `cubepop_package_${CFG.product_type}.glb`;
      link.href = url;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    },
    (err) => {
      console.error('GLB export error:', err);
      alert('GLB 내보내기 중 오류가 발생했습니다.');
    },
    { binary: true }
  );
});

document.getElementById('btn-snap').addEventListener('click', () => {
  renderer.render(scene, camera);
  const link = document.createElement('a');
  link.download = `cubepop_atelier_${CFG.product_type}.png`;
  link.href = renderer.domElement.toDataURL('image/png');
  link.click();
});

// 컨테이너 크기에 맞춰 카메라 비율과 렌더러 크기를 맞춥니다. 크기가 0이면(숨겨진 탭) false를 돌려줍니다.
function syncViewportSize() {
  const w = container.clientWidth;
  const h = container.clientHeight;
  if (w <= 0 || h <= 0) return false;
  if (renderer.domElement.width !== Math.round(w * renderer.getPixelRatio()) ||
      renderer.domElement.height !== Math.round(h * renderer.getPixelRatio())) {
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  }
  return true;
}

window.addEventListener('resize', syncViewportSize);
if (typeof ResizeObserver !== 'undefined') {
  new ResizeObserver(syncViewportSize).observe(container);
}

// 매 프레임 컨트롤을 갱신하고 장면을 그립니다. 화면이 숨겨져 있으면 그리지 않습니다.
function animate() {
  requestAnimationFrame(animate);
  if (!syncViewportSize()) return;
  controls.update();
  renderer.render(scene, camera);
}
animate();
