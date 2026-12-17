// CubePop 패키징 부티크 — 각지거나 둥근 모서리의 제품 상자
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

// 각지거나 둥근 모서리의 제품 상자를 만듭니다. ctx에는 build.js가 준비한 공통 재질 · 패턴이 들어 있습니다.
async function buildBox(ctx) {
  const { mProps, baseColor, patternType, patternRepeat, tileWorldSize, patImg, tileTex, solidBaseMat, baseMat } = ctx;

  const w = CFG.box_w || 1.7;
  const h = CFG.box_h || 2.55;
  const d = CFG.box_d || 0.95;
  const isRounded = (CFG.box_corner === 'rounded');
  const patRepX = Math.max(1, w / tileWorldSize);

  const frontTex = await createLabelTexture(CFG.image_url, {
    width: 1024,
    height: Math.max(256, Math.round(1024 * (h / w))),
    bgColor: CFG.base_color || '#FAF8F5',
    transparentBg: isRounded,
    patternType: patternType,
    patImg: patImg,
    patternRepeat: patRepX,
    scale: CFG.img_scale ?? 0.86,
    offsetY: CFG.img_offset_y ?? 0
  });

  const frontMat = new THREE.MeshStandardMaterial({
    map: frontTex,
    transparent: isRounded,
    roughness: mProps.roughness,
    metalness: mProps.metalness
  });

  if (isRounded) {
    const rad = Math.min(w, d) * 0.16;
    const shape = makeRoundedRectShape(w, d, rad);
    const bevel = Math.min(w, h, d) * 0.045;
    const extGeo = new THREE.ExtrudeGeometry(shape, {
      depth: Math.max(0.1, h - bevel * 2),
      bevelEnabled: true,
      bevelThickness: bevel,
      bevelSize: bevel,
      bevelSegments: 6,
      curveSegments: 16
    });
    extGeo.rotateX(-Math.PI / 2);
    extGeo.center();
    if (tileTex) applyWorldSpaceBoxUVs(extGeo, tileWorldSize);
    const boxMesh = new THREE.Mesh(extGeo, baseMat);
    boxMesh.position.y = h / 2;
    boxMesh.castShadow = true;
    boxMesh.receiveShadow = true;
    productGroup.add(boxMesh);

    const pw = w * 0.84;
    const ph = h * 0.88;
    const fPlane = new THREE.Mesh(new THREE.PlaneGeometry(pw, ph), frontMat);
    fPlane.position.set(0, h / 2, d / 2 + bevel + 0.008);
    productGroup.add(fPlane);
    if (CFG.apply_all_sides) {
      const bPlane = new THREE.Mesh(new THREE.PlaneGeometry(pw, ph), frontMat);
      bPlane.rotation.y = Math.PI;
      bPlane.position.set(0, h / 2, -(d / 2 + bevel + 0.008));
      productGroup.add(bPlane);
    }
  } else {
    const boxGeo = new THREE.BoxGeometry(w, h, d);
    if (tileTex) applyWorldSpaceBoxUVs(boxGeo, tileWorldSize);
    const materials = CFG.apply_all_sides
      ? [frontMat, frontMat, baseMat, baseMat, frontMat, frontMat]
      : [baseMat, baseMat, baseMat, baseMat, frontMat, baseMat];

    const boxMesh = new THREE.Mesh(boxGeo, materials);
    boxMesh.position.y = h / 2;
    boxMesh.castShadow = true;
    boxMesh.receiveShadow = true;
    productGroup.add(boxMesh);

    const edgeGeo = new THREE.EdgesGeometry(boxGeo);
    const edgeMat = new THREE.LineBasicMaterial({
      color: 0x000000,
      transparent: true,
      opacity: 0.07
    });
    const edges = new THREE.LineSegments(edgeGeo, edgeMat);
    edges.position.copy(boxMesh.position);
    productGroup.add(edges);
  }

  floor.position.y = 0;
  controls.target.set(0, h / 2, 0);

}
