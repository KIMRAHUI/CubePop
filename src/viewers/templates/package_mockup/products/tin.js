// CubePop 패키징 부티크 — 원형 또는 사각 과자 틴케이스
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

// 원형 · 사각 과자 틴케이스 본체와 뚜껑을 만듭니다. ctx에는 build.js가 준비한 공통 재질 · 패턴이 들어 있습니다.
async function buildTin(ctx) {
  const { mProps, baseColor, patternType, patternRepeat, tileWorldSize, patImg, tileTex, solidBaseMat, baseMat } = ctx;

  // 쿠키 및 과자 틴케이스 — 본체 벽면과 뚜껑에 각각 비율에 맞춘 UV를 적용합니다
  const r = CFG.tin_radius || 1.25;
  const h = CFG.tin_height || 0.85;
  const tinShape = CFG.tin_shape || 'round';
  const wallRepX = Math.max(2, Math.round((2 * Math.PI * r) / tileWorldSize));
  const wallRepY = Math.max(0.5, (h * 0.78) / tileWorldSize);
  const wallTex = cloneRepeatedTex(tileTex, wallRepX, wallRepY);

  const tinWallMat = new THREE.MeshStandardMaterial({
    color: wallTex ? new THREE.Color('#FFFFFF') : baseColor,
    map: wallTex || null,
    roughness: Math.min(mProps.roughness, 0.34),
    metalness: Math.max(mProps.metalness, 0.42)
  });
  // 뚜껑 가장자리의 변형이나 찢김을 방지하는 단색 뚜껑 테두리를 만듭니다
  const tinLidMat = new THREE.MeshStandardMaterial({
    color: baseColor,
    roughness: Math.min(mProps.roughness, 0.30),
    metalness: Math.max(mProps.metalness, 0.45)
  });
  const rimMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color('#D4C39A'),
    roughness: 0.22,
    metalness: 0.85
  });

  const topTex = await createLabelTexture(CFG.image_url, {
    width: 1024,
    height: 1024,
    bgColor: CFG.base_color || '#FAF8F5',
    transparentBg: false,
    patternType: patternType,
    patImg: patImg,
    patternRepeat: Math.max(1, (2 * r) / tileWorldSize),
    scale: CFG.img_scale ?? 0.82,
    offsetY: CFG.img_offset_y ?? 0
  });
  const topMat = new THREE.MeshStandardMaterial({
    map: topTex,
    roughness: 0.32,
    metalness: 0.25
  });

  if (tinShape === 'square') {
    const s = r * 1.85;
    const cr = s * 0.16;
    const bodyShape = makeRoundedRectShape(s, s, cr);
    const bodyGeo = new THREE.ExtrudeGeometry(bodyShape, {
      depth: h * 0.78,
      bevelEnabled: true,
      bevelThickness: 0.03,
      bevelSize: 0.03,
      bevelSegments: 4
    });
    bodyGeo.rotateX(-Math.PI / 2);
    if (tileTex) applyWorldSpaceBoxUVs(bodyGeo, tileWorldSize);
    const bodyMesh = new THREE.Mesh(bodyGeo, baseMat);
    bodyMesh.position.y = 0.03;
    bodyMesh.castShadow = true;
    bodyMesh.receiveShadow = true;
    productGroup.add(bodyMesh);

    const lidShape = makeRoundedRectShape(s + 0.07, s + 0.07, cr);
    const lidGeo = new THREE.ExtrudeGeometry(lidShape, {
      depth: h * 0.24,
      bevelEnabled: true,
      bevelThickness: 0.035,
      bevelSize: 0.035,
      bevelSegments: 5
    });
    lidGeo.rotateX(-Math.PI / 2);
    const lidMesh = new THREE.Mesh(lidGeo, tinLidMat);
    lidMesh.position.y = h * 0.74;
    lidMesh.castShadow = true;
    productGroup.add(lidMesh);

    const artPlate = new THREE.Mesh(new THREE.PlaneGeometry(s * 0.78, s * 0.78), topMat);
    artPlate.rotation.x = -Math.PI / 2;
    artPlate.position.y = h * 0.98 + 0.042;
    productGroup.add(artPlate);
  } else {
    const bodyMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(r, r, h * 0.78, 72, 1, false),
      [tinWallMat, tinLidMat, tinLidMat]
    );
    bodyMesh.position.y = h * 0.39;
    bodyMesh.castShadow = true;
    bodyMesh.receiveShadow = true;
    productGroup.add(bodyMesh);

    const lidMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(r + 0.04, r + 0.04, h * 0.25, 72),
      tinLidMat
    );
    lidMesh.position.y = h * 0.875;
    lidMesh.castShadow = true;
    productGroup.add(lidMesh);

    const rimRing = new THREE.Mesh(
      new THREE.TorusGeometry(r + 0.038, 0.024, 16, 72),
      rimMat
    );
    rimRing.rotation.x = Math.PI / 2;
    rimRing.position.y = h * 0.75;
    productGroup.add(rimRing);

    const topDisc = new THREE.Mesh(new THREE.CircleGeometry(r * 0.92, 72), topMat);
    topDisc.rotation.x = -Math.PI / 2;
    topDisc.position.y = h + 0.006;
    productGroup.add(topDisc);

    const sideTex = await createLabelTexture(CFG.image_url, {
      width: 1400,
      height: 420,
      bgColor: CFG.base_color || '#FAF8F5',
      transparentBg: true,
      scale: 0.75,
      offsetY: 0
    });
    const sideWrap = new THREE.Mesh(
      new THREE.CylinderGeometry(r + 0.008, r + 0.008, h * 0.62, 72, 1, true, -Math.PI * 0.45, Math.PI * 0.9),
      new THREE.MeshStandardMaterial({ map: sideTex, transparent: true, roughness: 0.38 })
    );
    sideWrap.position.y = h * 0.38;
    productGroup.add(sideWrap);
  }

  floor.position.y = 0;
  controls.target.set(0, h * 0.52, 0);

}
