// CubePop 패키징 부티크 — 캔버스 패턴, 라벨 텍스트, 재질과 UV 처리 도우미
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

// data URL을 <img>로 불러옵니다. 실패하거나 값이 없으면 null을 돌려줍니다.
function loadHtmlImage(dataUrl) {
  return new Promise((resolve) => {
    if (!dataUrl) { resolve(null); return; }
    const im = new Image();
    im.onload = () => resolve(im);
    im.onerror = () => resolve(null);
    im.src = dataUrl;
  });
}

// 캔버스를 바탕색으로 채우고 선택한 패턴(내장 4종 또는 커스텀 이미지)을 반복해 그립니다.
function drawPatternFill(ctx, w, h, bgColor, patternType, patImg, repeatCount) {
  ctx.fillStyle = bgColor || '#FAF8F5';
  ctx.fillRect(0, 0, w, h);

  if (!patternType || patternType === 'none') return;
  const rep = Math.max(1, Math.min(10, Number(repeatCount) || 3));

  if (patternType === 'custom' && patImg) {
    const tileW = w / rep;
    const tileH = tileW * (patImg.height / Math.max(1, patImg.width));
    const cols = Math.ceil(w / tileW) + 1;
    const rows = Math.ceil(h / tileH) + 1;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        ctx.drawImage(patImg, c * tileW, r * tileH, tileW, tileH);
      }
    }
    return;
  }

  // 배경 밝기를 기준으로 스튜디오 조명 아래에서도 선명하게 보이는 액센트 색상을 선택합니다
  const colObj = new THREE.Color(bgColor || '#FAF8F5');
  const luma = 0.299 * colObj.r + 0.587 * colObj.g + 0.114 * colObj.b;
  const accent = luma < 0.45 ? 'rgba(218, 194, 138, 0.42)' : 'rgba(138, 109, 59, 0.36)';
  const accent2 = luma < 0.45 ? 'rgba(255, 255, 255, 0.22)' : 'rgba(38, 34, 29, 0.20)';
  const step = w / (rep * 2.5);

  ctx.save();
  if (patternType === 'stripe') {
    ctx.fillStyle = accent;
    for (let x = 0; x < w; x += step) {
      ctx.fillRect(x, 0, step * 0.42, h);
    }
  } else if (patternType === 'dot') {
    ctx.fillStyle = accent;
    const r = Math.max(4, step * 0.16);
    for (let row = 0; row * step < h + step; row++) {
      const off = (row % 2) * (step * 0.5);
      for (let x = -step; x < w + step; x += step) {
        ctx.beginPath();
        ctx.arc(x + off, row * step, r, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  } else if (patternType === 'check') {
    ctx.fillStyle = accent;
    for (let x = 0; x < w; x += step) {
      ctx.fillRect(x, 0, step * 0.45, h);
    }
    ctx.fillStyle = accent2;
    for (let y = 0; y < h; y += step) {
      ctx.fillRect(0, y, w, step * 0.45);
    }
  } else if (patternType === 'diamond') {
    ctx.strokeStyle = accent;
    ctx.lineWidth = Math.max(2, step * 0.035);
    for (let y = -step; y < h + step; y += step) {
      for (let x = -step; x < w + step; x += step) {
        const cx = x + step * 0.5;
        const cy = y + step * 0.5;
        ctx.beginPath();
        ctx.moveTo(cx, y);
        ctx.lineTo(x + step, cy);
        ctx.lineTo(cx, y + step);
        ctx.lineTo(x, cy);
        ctx.closePath();
        ctx.stroke();
        ctx.fillStyle = accent2;
        ctx.beginPath();
        ctx.arc(cx, cy, Math.max(2.5, step * 0.06), 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }
  ctx.restore();
}

// 본체에 반복해서 입힐 1024px 패턴 텍스처를 만듭니다. 패턴이 없으면 null입니다.
async function createBasePatternTexture(bgColor, patternType, patImg, repeatCount) {
  if (!patternType || patternType === 'none') return null;
  if (patternType === 'custom' && !patImg) return null;
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 1024;
  const ctx = canvas.getContext('2d');
  drawPatternFill(ctx, 1024, 1024, bgColor, patternType, patImg, repeatCount);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  tex.needsUpdate = true;
  return tex;
}

// 라벨 배경(투명·패턴·AI 한 장 그림) 위에 사용자 로고 아트워크를 크기·위치에 맞춰 올린 텍스처를 만듭니다.
async function createLabelTexture(imageDataUrl, opts) {
  const canvas = document.createElement('canvas');
  canvas.width = opts.width || 1024;
  canvas.height = opts.height || 1024;
  const ctx = canvas.getContext('2d');

  if (!opts.transparentBg) {
    drawPatternFill(
      ctx,
      canvas.width,
      canvas.height,
      opts.bgColor || '#FAF8F5',
      opts.patternType || 'none',
      opts.patImg || null,
      opts.patternRepeat || 3
    );
  } else {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
  }

  // AI "한 장 그림"이 있으면 전면 배경 아트워크로 먼저 깔고, 사용자 로고는 그 위에 유지합니다.
  let hasSingleArt = false;
  if (CFG.single_art_url) {
    const artImg = await loadHtmlImage(CFG.single_art_url);
    if (artImg) {
      const cover = Math.max(canvas.width / artImg.width, canvas.height / artImg.height);
      const dw = artImg.width * cover;
      const dh = artImg.height * cover;
      ctx.drawImage(artImg, (canvas.width - dw) / 2, (canvas.height - dh) / 2, dw, dh);
      hasSingleArt = true;
    }
  }

  const finish = () => {
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    tex.needsUpdate = true;
    return tex;
  };

  if (!imageDataUrl) {
    if (hasSingleArt) {
      return finish();
    }
    // Dior에서 영감을 받은 기본 하이엔드 향수 라벨
    const pad = Math.round(Math.min(canvas.width, canvas.height) * 0.08);
    ctx.strokeStyle = 'rgba(17, 17, 17, 0.24)';
    ctx.lineWidth = 4;
    ctx.strokeRect(pad, pad, canvas.width - pad * 2, canvas.height - pad * 2);

    ctx.strokeStyle = 'rgba(184, 155, 94, 0.55)';
    ctx.lineWidth = 2;
    ctx.strokeRect(pad + 14, pad + 14, canvas.width - (pad + 14) * 2, canvas.height - (pad + 14) * 2);

    const cx = canvas.width / 2;
    const cy = canvas.height / 2;

    ctx.fillStyle = '#8A8377';
    ctx.font = '500 22px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('MAISON', cx, cy - 110);

    ctx.fillStyle = '#111111';
    ctx.font = '600 72px Georgia, serif';
    ctx.fillText('CUBEPOP', cx, cy - 36);

    // 얇은 금색 가로선
    ctx.strokeStyle = '#B89B5E';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx - 80, cy + 20);
    ctx.lineTo(cx + 80, cy + 20);
    ctx.stroke();

    ctx.fillStyle = '#4A4640';
    ctx.font = '400 24px Georgia, serif';
    ctx.fillText('EAU DE CRÉATION · N°01', cx, cy + 68);

    ctx.fillStyle = '#8A8377';
    ctx.font = '500 18px Inter, sans-serif';
    ctx.fillText('PARIS — SEOUL', cx, cy + 124);

    return finish();
  }

  const img = await loadHtmlImage(imageDataUrl);
  if (img) {
    const scale = opts.scale ?? 0.85;
    const offsetY = opts.offsetY ?? 0;
    const maxW = canvas.width * scale;
    const maxH = canvas.height * scale;
    const ratio = Math.min(maxW / img.width, maxH / img.height);
    const drawW = img.width * ratio;
    const drawH = img.height * ratio;
    const dx = (canvas.width - drawW) / 2;
    const dy = (canvas.height - drawH) / 2 + offsetY * canvas.height * 0.25;
    ctx.drawImage(img, dx, dy, drawW, drawH);
  }
  return finish();
}

// 표면 질감 이름을 three.js 재질의 거칠기 · 금속성 값으로 바꿉니다.
function materialProps(finishType) {
  if (finishType === 'glossy') return { roughness: 0.16, metalness: 0.06 };
  if (finishType === 'metallic') return { roughness: 0.24, metalness: 0.78 };
  if (finishType === 'satin') return { roughness: 0.38, metalness: 0.12 };
  return { roughness: 0.72, metalness: 0.02 }; // 무광
}

const productGroup = new THREE.Group();
scene.add(productGroup);

// 둥근 모서리 사각형 단면을 만듭니다(박스 · 틴케이스 압출용).
function makeRoundedRectShape(w, h, r) {
  const s = new THREE.Shape();
  const rr = Math.min(r, w * 0.45, h * 0.45);
  const x = -w / 2, y = -h / 2;
  s.moveTo(x + rr, y);
  s.lineTo(x + w - rr, y);
  s.quadraticCurveTo(x + w, y, x + w, y + rr);
  s.lineTo(x + w, y + h - rr);
  s.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
  s.lineTo(x + rr, y + h);
  s.quadraticCurveTo(x, y + h, x, y + h - rr);
  s.lineTo(x, y + rr);
  s.quadraticCurveTo(x, y, x + rr, y);
  return s;
}

// 월드 공간 박스 UV 정규화: 앞면, 측면, 상단 면의 패턴 비율을 1:1로 유지합니다(늘어짐 방지)
function applyWorldSpaceBoxUVs(geo, tileWorldSize) {
  const pos = geo.attributes.position;
  const nrm = geo.attributes.normal;
  const uv = geo.attributes.uv;
  const s = 1.0 / Math.max(0.15, tileWorldSize);
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    const nx = Math.abs(nrm.getX(i)), ny = Math.abs(nrm.getY(i)), nz = Math.abs(nrm.getZ(i));
    if (ny >= nx && ny >= nz) {
      uv.setXY(i, x * s, z * s);
    } else if (nx >= ny && nx >= nz) {
      uv.setXY(i, z * s, y * s);
    } else {
      uv.setXY(i, x * s, y * s);
    }
  }
  uv.needsUpdate = true;
}

// 부품별 반복 배율을 조정하여 실제 크기에 맞출 수 있는 하나의 매끈한 1x1 타일 텍스처를 생성합니다
async function createPatternTileTexture(bgColor, patternType, patImg) {
  if (!patternType || patternType === 'none') return null;
  if (patternType === 'custom' && !patImg) return null;
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext('2d');
  drawPatternFill(ctx, 512, 512, bgColor, patternType, patImg, 1);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  tex.needsUpdate = true;
  return tex;
}

// 타일 텍스처를 복제해 면 크기에 맞는 가로 · 세로 반복 횟수를 지정합니다.
function cloneRepeatedTex(tileTex, repX, repY) {
  if (!tileTex) return null;
  const t = tileTex.clone();
  t.wrapS = THREE.RepeatWrapping;
  t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(repX, repY);
  t.needsUpdate = true;
  return t;
}

