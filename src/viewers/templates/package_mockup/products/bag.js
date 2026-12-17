// CubePop 패키징 부티크 — 입체 로프 손잡이가 있는 부티크 쇼핑백
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

// 부티크 쇼핑백 본체와 입체 로프 손잡이를 만듭니다. ctx에는 build.js가 준비한 공통 재질 · 패턴이 들어 있습니다.
async function buildBag(ctx) {
  const { mProps, baseColor, patternType, patternRepeat, tileWorldSize, patImg, tileTex, solidBaseMat, baseMat } = ctx;

  // 로프 또는 리본 손잡이가 있는 고급 부티크 쇼핑백
  const w = CFG.bag_w || 2.1;
  const h = CFG.bag_h || 2.4;
  const d = CFG.bag_d || 0.92;

  const frontTex = await createLabelTexture(CFG.image_url, {
    width: 1024,
    height: Math.max(256, Math.round(1024 * (h / w))),
    bgColor: CFG.base_color || '#FAF8F5',
    transparentBg: false,
    patternType: patternType,
    patImg: patImg,
    patternRepeat: patternRepeat,
    scale: CFG.img_scale ?? 0.78,
    offsetY: CFG.img_offset_y ?? 0.05
  });
  const frontMat = new THREE.MeshStandardMaterial({
    map: frontTex,
    roughness: mProps.roughness,
    metalness: mProps.metalness
  });

  const bagMats = CFG.apply_all_sides
    ? [baseMat, baseMat, baseMat, baseMat, frontMat, frontMat]
    : [baseMat, baseMat, baseMat, baseMat, frontMat, baseMat];

  const bagGeo = new THREE.BoxGeometry(w, h, d);
  if (tileTex) applyWorldSpaceBoxUVs(bagGeo, tileWorldSize);
  const bagMesh = new THREE.Mesh(bagGeo, bagMats);
  bagMesh.position.y = h / 2;
  bagMesh.castShadow = true;
  bagMesh.receiveShadow = true;
  productGroup.add(bagMesh);

  // 어두운 함몰형 내부 상단 테두리
  const innerMat = new THREE.MeshStandardMaterial({ color: 0x262421, roughness: 0.9 });
  const innerTop = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.94, d * 0.86), innerMat);
  innerTop.rotation.x = -Math.PI / 2;
  innerTop.position.y = h + 0.004;
  productGroup.add(innerTop);

  // 은은한 측면 거셋 접힘선
  const creaseMat = new THREE.LineBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.12 });
  for (const sx of [-w / 2 - 0.004, w / 2 + 0.004]) {
    const pts = [new THREE.Vector3(sx, 0.12, 0), new THREE.Vector3(sx, h - 0.04, 0)];
    productGroup.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), creaseMat));
  }

  // 금속 아일렛과 한 쌍의 아치형 손잡이
  const handleCol = new THREE.Color(CFG.cap_color || '#111111');
  const handleMat = new THREE.MeshStandardMaterial({ color: handleCol, roughness: 0.48, metalness: 0.18 });
  const grommetMat = new THREE.MeshStandardMaterial({ color: 0xC5A869, roughness: 0.25, metalness: 0.85 });
  const hx = w * 0.24;
  const archH = Math.min(0.85, h * 0.34);

  for (const sz of [d / 2 + 0.008, -(d / 2 + 0.008)]) {
    for (const gx of [-hx, hx]) {
      const grom = new THREE.Mesh(new THREE.TorusGeometry(0.045, 0.012, 12, 24), grommetMat);
      grom.position.set(gx, h - 0.22, sz);
      productGroup.add(grom);
    }
    const curve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-hx, h - 0.22, sz),
      new THREE.Vector3(-hx * 0.92, h + archH * 0.72, sz),
      new THREE.Vector3(0, h + archH, sz),
      new THREE.Vector3(hx * 0.92, h + archH * 0.72, sz),
      new THREE.Vector3(hx, h - 0.22, sz),
    ]);
    const handleMesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 36, 0.032, 12, false), handleMat);
    handleMesh.castShadow = true;
    productGroup.add(handleMesh);
  }

  floor.position.y = 0;
  controls.target.set(0, h * 0.56, 0);

}
