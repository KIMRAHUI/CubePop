// CubePop 패키징 부티크 — 다섯 가지 분사구를 지원하는 스프레이 용기의 기본값
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

// 스프레이 용기 본체 · 라벨 · 분사구를 만듭니다. ctx에는 build.js가 준비한 공통 재질 · 패턴이 들어 있습니다.
async function buildSpray(ctx) {
  const { mProps, baseColor, patternType, patternRepeat, tileWorldSize, patImg, tileTex, solidBaseMat, baseMat } = ctx;

  // 다섯 가지 분사구 디자인을 지원하는 전용 스프레이 용기(롱 노즐 / 트리거 / 펌프 / 캡형 미스트 / 드로퍼)
  const radius = CFG.bottle_radius || 0.72;
  const bodyH = CFG.bottle_height || 2.25;
  const nozzleStyle = CFG.nozzle_style || 'atomizer';

  const pts = [
    new THREE.Vector2(0.0, 0.0),
    new THREE.Vector2(radius * 0.94, 0.0),
    new THREE.Vector2(radius, 0.08),
    new THREE.Vector2(radius, bodyH),
    new THREE.Vector2(radius * 0.96, bodyH + 0.14),
    new THREE.Vector2(radius * 0.62, bodyH + 0.42),
    new THREE.Vector2(radius * 0.36, bodyH + 0.52),
    new THREE.Vector2(radius * 0.36, bodyH + 0.74),
    new THREE.Vector2(0.0, bodyH + 0.74)
  ];

  const bottleGeo = new THREE.LatheGeometry(pts, 72);
  // 목과 어깨 부분은 단색으로 유지하여 패턴이 목에서 절대 찌그러지지 않게 합니다
  const bottleMesh = new THREE.Mesh(bottleGeo, solidBaseMat);
  bottleMesh.castShadow = true;
  bottleMesh.receiveShadow = true;
  productGroup.add(bottleMesh);

  // 원통형 용기 본체에 비율에 맞춘 1:1 패턴을 깔끔하게 적용합니다
  if (tileTex) {
    const bPatTex = cloneRepeatedTex(
      tileTex,
      Math.max(2, Math.round((2 * Math.PI * radius) / tileWorldSize)),
      Math.max(1, (bodyH * 0.94) / tileWorldSize)
    );
    const bPatMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(radius + 0.004, radius + 0.004, bodyH * 0.94, 72, 1, true),
      new THREE.MeshStandardMaterial({
        map: bPatTex,
        roughness: mProps.roughness,
        metalness: mProps.metalness
      })
    );
    bPatMesh.position.y = bodyH * 0.52;
    productGroup.add(bPatMesh);
  }

  const capHex = CFG.cap_color || '#111111';
  const isMetallicCap = (capHex === '#C5A869' || capHex === '#CBD5E1' || capHex === '#B89B5E' || capHex === '#D4A59A');
  const collarMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(capHex),
    roughness: isMetallicCap ? 0.22 : 0.30,
    metalness: isMetallicCap ? 0.85 : 0.12
  });
  const collar = new THREE.Mesh(
    new THREE.CylinderGeometry(radius * 0.42, radius * 0.42, 0.28, 48),
    collarMat
  );
  collar.position.y = bodyH + 0.68;
  collar.castShadow = true;
  productGroup.add(collar);

  if (nozzleStyle === 'long_nozzle') {
    // 롱넥 확장형 스프레이 노즐(예: 목구멍형 미스트 또는 산업용 롱 어플리케이터)
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.20, radius * 0.24, 0.30, 32), collarMat);
    neck.position.y = bodyH + 0.94;
    productGroup.add(neck);
    const head = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.26, radius * 0.26, 0.26, 36), collarMat);
    head.position.y = bodyH + 1.18;
    head.castShadow = true;
    productGroup.add(head);
    const longArm = new THREE.Mesh(
      new THREE.CylinderGeometry(0.045, 0.065, radius * 1.65, 24),
      new THREE.MeshStandardMaterial({ color: 0xf4f4f6, roughness: 0.32 })
    );
    longArm.rotation.x = Math.PI / 2;
    longArm.position.set(0, bodyH + 1.20, radius * 0.95);
    longArm.castShadow = true;
    productGroup.add(longArm);
    const tip = new THREE.Mesh(
      new THREE.CylinderGeometry(0.06, 0.05, 0.09, 20),
      collarMat
    );
    tip.rotation.x = Math.PI / 2;
    tip.position.set(0, bodyH + 1.20, radius * 1.76);
    productGroup.add(tip);
  } else if (nozzleStyle === 'pump') {
    // 가로 출구가 있는 로션 또는 미스트 펌프 헤드
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.16, radius * 0.16, 0.42, 32), collarMat);
    neck.position.y = bodyH + 1.00;
    productGroup.add(neck);
    const head = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.30, radius * 0.28, 0.26, 36), collarMat);
    head.position.y = bodyH + 1.24;
    head.castShadow = true;
    productGroup.add(head);
    const spout = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.11, radius * 0.92), collarMat);
    spout.position.set(0, bodyH + 1.26, radius * 0.42);
    spout.rotation.x = 0.12;
    spout.castShadow = true;
    productGroup.add(spout);
  } else if (nozzleStyle === 'trigger') {
    // 인체공학적 트리거 스프레이 헤드
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.22, radius * 0.28, 0.32, 32), collarMat);
    neck.position.y = bodyH + 0.94;
    productGroup.add(neck);
    const barrel = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.30, radius * 1.15), collarMat);
    barrel.position.set(0, bodyH + 1.18, radius * 0.22);
    barrel.castShadow = true;
    productGroup.add(barrel);
    const tip = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.11, 0.18, 24), new THREE.MeshStandardMaterial({ color: 0xe5e7eb, roughness: 0.3 }));
    tip.rotation.x = Math.PI / 2;
    tip.position.set(0, bodyH + 1.18, radius * 0.84);
    productGroup.add(tip);
    const lever = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.42, 0.08), collarMat);
    lever.position.set(0, bodyH + 0.96, radius * 0.56);
    lever.rotation.x = -0.38;
    productGroup.add(lever);
  } else if (nozzleStyle === 'dropper') {
    // 고급 세럼 드로퍼 피펫
    const bulbMat = new THREE.MeshStandardMaterial({ color: 0x22201E, roughness: 0.68, metalness: 0.04 });
    const bulb = new THREE.Mesh(new THREE.CapsuleGeometry(radius * 0.22, 0.32, 16, 32), bulbMat);
    bulb.position.y = bodyH + 1.06;
    bulb.castShadow = true;
    productGroup.add(bulb);
  } else if (nozzleStyle === 'jewel') {
    // 조형적인 구형 보석 캡
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.20, radius * 0.24, 0.22, 32), collarMat);
    neck.position.y = bodyH + 0.90;
    productGroup.add(neck);
    const sphere = new THREE.Mesh(new THREE.SphereGeometry(radius * 0.46, 48, 36), collarMat);
    sphere.position.y = bodyH + 1.24;
    sphere.castShadow = true;
    productGroup.add(sphere);
  } else {
    // 클래식 파인 미스트 아토마이저
    const stem = new THREE.Mesh(
      new THREE.CylinderGeometry(radius * 0.24, radius * 0.24, 0.34, 36),
      collarMat
    );
    stem.position.y = bodyH + 0.96;
    stem.castShadow = true;
    productGroup.add(stem);

    const nozzle = new THREE.Mesh(
      new THREE.CylinderGeometry(0.055, 0.055, 0.08, 24),
      new THREE.MeshStandardMaterial({ color: 0xe5e7eb, roughness: 0.35 })
    );
    nozzle.rotation.x = Math.PI / 2;
    nozzle.position.set(0, bodyH + 1.0, radius * 0.23);
    productGroup.add(nozzle);

    if (CFG.show_cap) {
      const overCap = new THREE.Mesh(
        new THREE.CylinderGeometry(radius * 0.48, radius * 0.50, 0.64, 48),
        new THREE.MeshPhysicalMaterial({
          color: 0xffffff,
          transparent: true,
          opacity: 0.30,
          roughness: 0.06,
          metalness: 0.0,
          transmission: 0.45
        })
      );
      overCap.position.y = bodyH + 0.88;
      productGroup.add(overCap);
    }
  }

  const labelCoverage = (CFG.label_wrap_deg || 190) * (Math.PI / 180);
  const labelH = bodyH * (CFG.label_height_ratio || 0.72);
  const thetaStart = -labelCoverage / 2;

  const labelTex = await createLabelTexture(CFG.image_url, {
    width: 1400,
    height: Math.max(300, Math.round(1400 * (labelH / (radius * labelCoverage)))),
    bgColor: CFG.label_bg_color || '#FAF8F5',
    transparentBg: Boolean(CFG.label_transparent),
    scale: CFG.img_scale ?? 0.88,
    offsetY: CFG.img_offset_y ?? 0
  });

  const labelGeo = new THREE.CylinderGeometry(
    radius + 0.008,
    radius + 0.008,
    labelH,
    72,
    1,
    true,
    thetaStart,
    labelCoverage
  );
  const labelMat = new THREE.MeshStandardMaterial({
    map: labelTex,
    transparent: Boolean(CFG.label_transparent),
    roughness: 0.42,
    metalness: 0.02
  });
  const labelMesh = new THREE.Mesh(labelGeo, labelMat);
  labelMesh.position.y = bodyH * 0.52;
  productGroup.add(labelMesh);

  floor.position.y = 0;
  controls.target.set(0, (bodyH + 0.75) / 2, 0);
}
