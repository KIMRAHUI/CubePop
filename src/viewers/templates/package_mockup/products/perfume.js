// CubePop 패키징 부티크 — 세 가지 향수병과 네 가지 캡 디자인
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

// 향수병 실루엣 · 라벨 · 캡을 만듭니다. ctx에는 build.js가 준비한 공통 재질 · 패턴이 들어 있습니다.
async function buildPerfume(ctx) {
  const { mProps, baseColor, patternType, patternRepeat, tileWorldSize, patImg, tileTex, solidBaseMat, baseMat } = ctx;

  // 오트 쿠튀르 향수 플라콘(사각형 / 원통형 / 둥근 아치형, 두꺼운 유리 받침 및 4종의 쿠튀르 캡)
  const radius = CFG.bottle_radius || 0.82;
  const bodyH = CFG.bottle_height || 2.15;
  const pShape = CFG.perfume_shape || 'square';
  const pCap = CFG.perfume_cap || 'square_cap';
  const capHex = CFG.cap_color || '#C5A869';
  const isMetallicCap = (capHex === '#C5A869' || capHex === '#CBD5E1' || capHex === '#B89B5E');
  const capMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(capHex),
    roughness: isMetallicCap ? 0.20 : 0.28,
    metalness: isMetallicCap ? 0.88 : 0.14
  });
  const glassBaseMat = new THREE.MeshPhysicalMaterial({
    color: 0xffffff,
    transparent: true,
    opacity: 0.42,
    roughness: 0.06,
    metalness: 0.0,
    transmission: 0.55
  });

  const bw = radius * 2.05;
  const bd = radius * 1.15;
  const glassH = 0.22;

  if (pShape === 'square' || pShape === 'arch') {
    // 두꺼운 크리스털 유리 받침 바닥
    const cr = pShape === 'arch' ? Math.min(bw, bd) * 0.34 : Math.min(bw, bd) * 0.10;
    const bShape = makeRoundedRectShape(bw, bd, cr);
    const baseGeo = new THREE.ExtrudeGeometry(bShape, {
      depth: glassH,
      bevelEnabled: true,
      bevelThickness: 0.025,
      bevelSize: 0.025,
      bevelSegments: 4
    });
    baseGeo.rotateX(-Math.PI / 2);
    const glassMesh = new THREE.Mesh(baseGeo, glassBaseMat);
    glassMesh.position.y = 0.025;
    glassMesh.castShadow = true;
    productGroup.add(glassMesh);

    const bodyGeo = new THREE.ExtrudeGeometry(bShape, {
      depth: bodyH - glassH,
      bevelEnabled: true,
      bevelThickness: 0.04,
      bevelSize: 0.04,
      bevelSegments: 5
    });
    bodyGeo.rotateX(-Math.PI / 2);
    if (tileTex) applyWorldSpaceBoxUVs(bodyGeo, tileWorldSize);
    const bodyMesh = new THREE.Mesh(bodyGeo, baseMat);
    bodyMesh.position.y = glassH + 0.02;
    bodyMesh.castShadow = true;
    bodyMesh.receiveShadow = true;
    productGroup.add(bodyMesh);

    // Dior 또는 Chanel 스타일의 중앙 배치 전면 라벨 플래크
    // 패턴 적용 시 병 본체 패턴이 잘 드러나도록 라벨 크기를 정제합니다
    const hasPat = Boolean(tileTex);
    const lw = bw * (hasPat ? 0.56 : 0.72);
    const lh = (bodyH - glassH) * (hasPat ? Math.min(0.52, CFG.label_height_ratio || 0.52) : (CFG.label_height_ratio || 0.68));
    const labelTex = await createLabelTexture(CFG.image_url, {
      width: 1024,
      height: Math.max(256, Math.round(1024 * (lh / lw))),
      bgColor: CFG.label_bg_color || '#FAF8F5',
      transparentBg: Boolean(CFG.label_transparent),
      scale: CFG.img_scale ?? 0.86,
      offsetY: CFG.img_offset_y ?? 0
    });
    const labelPlane = new THREE.Mesh(
      new THREE.PlaneGeometry(lw, lh),
      new THREE.MeshStandardMaterial({
        map: labelTex,
        transparent: Boolean(CFG.label_transparent),
        roughness: 0.40,
        metalness: 0.02
      })
    );
    labelPlane.position.set(0, glassH + (bodyH - glassH) * 0.52, bd / 2 + 0.046);
    productGroup.add(labelPlane);
  } else {
    // 세련된 원통형 오트 향수 플라콘(Jo Malone 또는 Dior Privée 스타일)
    const glassCyl = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius * 0.96, glassH, 72), glassBaseMat);
    glassCyl.position.y = glassH / 2;
    glassCyl.castShadow = true;
    productGroup.add(glassCyl);

    const bodyCyl = new THREE.Mesh(
      new THREE.CylinderGeometry(radius, radius, bodyH - glassH, 72),
      solidBaseMat
    );
    bodyCyl.position.y = glassH + (bodyH - glassH) / 2;
    bodyCyl.castShadow = true;
    bodyCyl.receiveShadow = true;
    productGroup.add(bodyCyl);

    if (tileTex) {
      const pTex = cloneRepeatedTex(
        tileTex,
        Math.max(2, Math.round((2 * Math.PI * radius) / tileWorldSize)),
        Math.max(1, (bodyH - glassH) / tileWorldSize)
      );
      const pWrap = new THREE.Mesh(
        new THREE.CylinderGeometry(radius + 0.004, radius + 0.004, bodyH - glassH, 72, 1, true),
        new THREE.MeshStandardMaterial({ map: pTex, roughness: mProps.roughness, metalness: mProps.metalness })
      );
      pWrap.position.y = glassH + (bodyH - glassH) / 2;
      productGroup.add(pWrap);
    }

    const hasPatCyl = Boolean(tileTex);
    const labelDeg = hasPatCyl ? Math.min(115, CFG.label_wrap_deg || 115) : (CFG.label_wrap_deg || 180);
    const labelCoverage = labelDeg * (Math.PI / 180);
    const labelH = (bodyH - glassH) * (hasPatCyl ? Math.min(0.52, CFG.label_height_ratio || 0.52) : (CFG.label_height_ratio || 0.68));
    const labelTex = await createLabelTexture(CFG.image_url, {
      width: 1400,
      height: Math.max(300, Math.round(1400 * (labelH / (radius * labelCoverage)))),
      bgColor: CFG.label_bg_color || '#FAF8F5',
      transparentBg: Boolean(CFG.label_transparent),
      scale: CFG.img_scale ?? 0.86,
      offsetY: CFG.img_offset_y ?? 0
    });
    const labelMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(radius + 0.009, radius + 0.009, labelH, 72, 1, true, -labelCoverage / 2, labelCoverage),
      new THREE.MeshStandardMaterial({ map: labelTex, transparent: Boolean(CFG.label_transparent), roughness: 0.42 })
    );
    labelMesh.position.y = glassH + (bodyH - glassH) * 0.52;
    productGroup.add(labelMesh);
  }

  // 향수 병의 금속 목 칼라
  const topY = bodyH + 0.04;
  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.27, 0.24, 48), capMat);
  neck.position.y = topY + 0.12;
  productGroup.add(neck);

  // 4종의 쿠튀르 향수 캡 디자인
  if (pCap === 'square_cap') {
    const sCap = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.58, 0.68), capMat);
    sCap.position.y = topY + 0.52;
    sCap.castShadow = true;
    productGroup.add(sCap);
  } else if (pCap === 'jewel') {
    const jCap = new THREE.Mesh(new THREE.SphereGeometry(0.38, 48, 36), capMat);
    jCap.position.y = topY + 0.56;
    jCap.castShadow = true;
    productGroup.add(jCap);
  } else if (pCap === 'open') {
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.26, 36), capMat);
    stem.position.y = topY + 0.34;
    productGroup.add(stem);
    const hole = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.06, 20), new THREE.MeshStandardMaterial({ color: 0x111111 }));
    hole.rotation.x = Math.PI / 2;
    hole.position.set(0, topY + 0.36, 0.17);
    productGroup.add(hole);
  } else {
    // 마그네틱 원통형 캡
    const cCap = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.62, 48), capMat);
    cCap.position.y = topY + 0.52;
    cCap.castShadow = true;
    productGroup.add(cCap);
  }

  floor.position.y = 0;
  controls.target.set(0, (bodyH + 0.65) / 2, 0);

}
