// CubePop 패키징 부티크 — 제품 빌더 호출기
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

// 공통 재질 · 패턴을 준비한 뒤 CFG.product_type에 맞는 제품 빌더를 호출합니다.
async function buildProduct() {
  const mProps = materialProps(CFG.finish || 'matte');
  const baseColor = new THREE.Color(CFG.base_color || '#FAF8F5');
  const patternType = CFG.pattern_type || 'none';
  const patternRepeat = Math.max(1, Number(CFG.pattern_repeat) || 3);
  // 패턴 타일 하나의 실제 월드 크기(반복 횟수가 높을수록 타일이 작아짐)
  const tileWorldSize = 2.6 / patternRepeat;
  const patImg = (patternType === 'custom' && CFG.pattern_image_url)
    ? await loadHtmlImage(CFG.pattern_image_url)
    : null;
  const tileTex = await createPatternTileTexture(
    CFG.base_color || '#FAF8F5',
    patternType,
    patImg
  );

  const solidBaseMat = new THREE.MeshStandardMaterial({
    color: baseColor,
    roughness: mProps.roughness,
    metalness: mProps.metalness
  });

  const baseMat = new THREE.MeshStandardMaterial({
    color: tileTex ? new THREE.Color('#FFFFFF') : baseColor,
    map: tileTex || null,
    roughness: mProps.roughness,
    metalness: mProps.metalness
  });

  const ctx = { mProps, baseColor, patternType, patternRepeat, tileWorldSize, patImg, tileTex, solidBaseMat, baseMat };
  const builders = {
    box: buildBox,
    tin: buildTin,
    cup: buildCup,
    bag: buildBag,
    perfume: buildPerfume,
  };
  await (builders[CFG.product_type] || buildSpray)(ctx);

  controls.update();
}
