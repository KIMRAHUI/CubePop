// CubePop 패키징 부티크 — 세 가지 뚜껑을 지원하는 카페 종이컵
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

// 카페 종이컵 본체와 선택한 뚜껑을 만듭니다. ctx에는 build.js가 준비한 공통 재질 · 패턴이 들어 있습니다.
async function buildCup(ctx) {
  const { mProps, baseColor, patternType, patternRepeat, tileWorldSize, patImg, tileTex, solidBaseMat, baseMat } = ctx;

  // 카페 종이컵 — 비율에 맞춘 원통 벽면 UV(가로 늘어짐 없음)
  const topR = CFG.cup_radius || 0.76;
  const botR = topR * 0.68;
  const cupH = CFG.cup_height || 2.15;
  const cupLid = CFG.cup_lid || 'flat';
  const avgR = (topR + botR) * 0.5;
  const cupTex = cloneRepeatedTex(
    tileTex,
    Math.max(2, Math.round((2 * Math.PI * avgR) / tileWorldSize)),
    Math.max(1, cupH / tileWorldSize)
  );
  const cupWallMat = new THREE.MeshStandardMaterial({
    color: cupTex ? new THREE.Color('#FFFFFF') : baseColor,
    map: cupTex || null,
    roughness: mProps.roughness,
    metalness: mProps.metalness
  });

  const cupMesh = new THREE.Mesh(
    new THREE.CylinderGeometry(topR, botR, cupH, 72),
    [cupWallMat, solidBaseMat, solidBaseMat]
  );
  cupMesh.position.y = cupH / 2;
  cupMesh.castShadow = true;
  cupMesh.receiveShadow = true;
  productGroup.add(cupMesh);

  // 말린 종이 테두리
  const lip = new THREE.Mesh(
    new THREE.TorusGeometry(topR, 0.032, 18, 72),
    new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.55 })
  );
  lip.rotation.x = Math.PI / 2;
  lip.position.y = cupH;
  productGroup.add(lip);

  // 테이퍼형 랩 아트워크
  const wrapDeg = (CFG.label_wrap_deg || 190) * (Math.PI / 180);
  const hRatio = CFG.label_height_ratio || 0.68;
  const yBot = cupH * (0.5 - hRatio / 2);
  const yTop = cupH * (0.5 + hRatio / 2);
  const rBot = botR + (topR - botR) * (yBot / cupH) + 0.009;
  const rTop = botR + (topR - botR) * (yTop / cupH) + 0.009;

  const cupLabelTex = await createLabelTexture(CFG.image_url, {
    width: 1400,
    height: Math.max(400, Math.round(1400 * ((cupH * hRatio) / (((rTop + rBot) * 0.5) * wrapDeg)))),
    bgColor: CFG.base_color || '#FAF8F5',
    transparentBg: Boolean(CFG.label_transparent),
    scale: CFG.img_scale ?? 0.85,
    offsetY: CFG.img_offset_y ?? 0
  });
  const labelMesh = new THREE.Mesh(
    new THREE.CylinderGeometry(rTop, rBot, cupH * hRatio, 72, 1, true, -wrapDeg / 2, wrapDeg),
    new THREE.MeshStandardMaterial({
      map: cupLabelTex,
      transparent: Boolean(CFG.label_transparent),
      roughness: 0.58,
      metalness: 0.02
    })
  );
  labelMesh.position.y = cupH * 0.5;
  productGroup.add(labelMesh);

  // 뚜껑 옵션
  const lidColor = new THREE.Color(CFG.cap_color || '#111111');
  if (cupLid === 'flat') {
    const lidMat = new THREE.MeshStandardMaterial({ color: lidColor, roughness: 0.35, metalness: 0.05 });
    const lidBase = new THREE.Mesh(new THREE.CylinderGeometry(topR + 0.055, topR + 0.06, 0.16, 72), lidMat);
    lidBase.position.y = cupH + 0.06;
    lidBase.castShadow = true;
    productGroup.add(lidBase);
    const lidTop = new THREE.Mesh(new THREE.CylinderGeometry(topR * 0.88, topR + 0.03, 0.14, 72), lidMat);
    lidTop.position.y = cupH + 0.21;
    productGroup.add(lidTop);
  } else if (cupLid === 'dome') {
    const domeMat = new THREE.MeshPhysicalMaterial({
      color: 0xffffff,
      transparent: true,
      opacity: 0.36,
      roughness: 0.08,
      transmission: 0.55
    });
    const domeRim = new THREE.Mesh(new THREE.CylinderGeometry(topR + 0.05, topR + 0.05, 0.09, 72), domeMat);
    domeRim.position.y = cupH + 0.04;
    productGroup.add(domeRim);
    const dome = new THREE.Mesh(
      new THREE.SphereGeometry(topR * 0.96, 48, 24, 0, Math.PI * 2, 0, Math.PI / 2),
      domeMat
    );
    dome.position.y = cupH + 0.06;
    productGroup.add(dome);
  }

  floor.position.y = 0;
  controls.target.set(0, cupH * 0.55, 0);

}
