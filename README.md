# CUBEPOP — Maison de 3D & Packaging Atelier

![Python](https://img.shields.io/badge/Python-3.11-111111?style=flat-square)
![PyTorch](https://img.shields.io/badge/PyTorch-2.6%20CUDA%2012.4-111111?style=flat-square)
![Gradio](https://img.shields.io/badge/Gradio-5.50-B89B5E?style=flat-square)
![Three.js](https://img.shields.io/badge/Three.js-WebGL%203D-B89B5E?style=flat-square)
![uv](https://img.shields.io/badge/Package%20Manager-uv-111111?style=flat-square)
[![Live Demo](https://img.shields.io/badge/🤗%20Live%20Demo-Hugging%20Face%20Space-B89B5E?style=flat-square)](https://huggingface.co/spaces/kimrahui/CubePop)

> 소비자용 8GB GPU(NVIDIA RTX 3060 Ti · Windows 11)에서 유료 외부 API 없이 생성형 AI를 로컬로 실행하는 **3D 아트토이 생성 · 6종 패키징 3D 목업 · 9:16 릴스 홍보영상** 웹앱  
> Powered by Stability AI (`Stable Fast 3D`, `SDXL-Turbo`)

**🔗 Live Demo:** [huggingface.co/spaces/kimrahui/CubePop](https://huggingface.co/spaces/kimrahui/CubePop) — 웹 데모 버전 (예시 3D 갤러리 · 6종 패키징 목업 · AI 패턴 예시 · 9:16 릴스 제작)

| 01 · 3D Sculpture Atelier | 02 · Packaging Boutique | 03 · Reels Studio |
|:---:|:---:|:---:|
| ![3D Sculpture Atelier](assets/screenshots/01_sculpture_atelier.png) | ![Packaging Boutique](assets/screenshots/02_packaging_boutique.png) | ![Reels Studio](assets/screenshots/03_reels_studio.png) |
| 사진 한 장 → 360° 3D 아트토이(`.glb`) | 6종 패키지 3D 목업 + AI 패턴·그림 생성 | 한글 배너 9:16 홍보영상(`.mp4`) |

<sub>스크린샷은 로컬 RTX GPU 실행 화면입니다. 예시 캐릭터는 모두 직접 제작한 오리지널 디자인입니다.</sub>

---

## Overview

CubePop은 3D 아트토이 생성(`.glb`), 6종 패키지 3D 목업(`.glb` / `.png`), 9:16 릴스 홍보영상(`.mp4`) 제작을 탭 3개로 나눠 담은 웹 애플리케이션입니다. 각 탭은 따로 사용하며, 필요하면 한 탭에서 내려받은 파일을 다른 탭에 올려 이어서 작업합니다.

### 생성형 AI가 쓰이는 곳

| 탭 | 생성형 AI (로컬 GPU 버전) | 그 외 처리 |
|:---|:---|:---|
| 01 · 3D Sculpture Atelier | 사진 한 장 → 3D 모델 생성 (`SF3D`, 사진에 없는 뒷면도 모델이 추정) | 배경 제거(`rembg`), 색 정리 · 받침대 등 후처리 |
| 02 · Packaging Boutique | 설명 문장 → 반복 패턴 · 한 장 그림 생성 (`SDXL-Turbo` 디퓨전 모델) | 패키지 3D 모형 렌더링(`Three.js`) |
| 03 · Reels Studio | 설명 프리셋 → 스튜디오 배경 생성 (`SDXL-Turbo`) | 턴테이블 렌더링, 한글 배너 · 영상 합성 |

웹 데모(Hugging Face Space)에서는 3D 모델은 미리 만든 예시를, 릴스 배경은 즉시 그리는 절차적 배경을 사용하며, 패키지 AI 패턴·그림은 ZeroGPU(`CUBEPOP_DEMO_ALLOW_AI_PATTERN=1`) 환경에서 프롬프트로 직접 생성하거나 미리 만든 예시를 선택할 수 있습니다. *(ZeroGPU 무료 티어는 하루 사용량 제한이 있을 수 있습니다.)*

- **Local GPU Inference**: 모든 AI 추론(`SF3D`, `SDXL-Turbo`, `rembg`)이 로컬 8GB VRAM GPU 및 CPU에서 실행됩니다. *(브라우저 3D 뷰어 `Three.js` · `<model-viewer>` 및 웹폰트는 CDN을 사용하므로 인터넷 연결이 필요합니다.)*
- **Two Editions**:
  - **로컬 GPU 버전 (기본)**: Windows 11 · Python 3.11 · NVIDIA CUDA GPU. 이미지 → 3D 생성(약 3초), SDXL-Turbo 패키지 패턴 · 릴스 배경 생성까지 전체 기능
  - **웹 데모 버전 (`CUBEPOP_DEMO=1`)**: Hugging Face Space. 3D 생성 대신 `examples/`의 예시 갤러리를 보여주고, 패키지 AI 패턴은 ZeroGPU(`CUBEPOP_DEMO_ALLOW_AI_PATTERN=1`)에서 프롬프트 직접 생성(세션당 10분 5회·100자·금지어 안전 필터, 하루 무료 할당량 제한)과 미리 만든 예시(`examples/patterns/`)를 함께 제공하며, 릴스는 즉시 스튜디오 배경으로 제작. 같은 코드베이스에서 환경 변수로만 전환
- **한글 폰트 내장**: 릴스 배너는 저장소에 포함된 `Noto Sans KR`(SIL OFL)을 우선 사용해 Windows · Linux 어디서나 한글이 깨지지 않음
- **3-Step Wizard UX**: 각 탭을 `01 → 02 → 03` 3단계 위저드로 구성해 복잡한 파라미터를 단계별로 정리했습니다.

---

## Core Modules

### 01 · 3D Sculpture Atelier
- **입력 가이드 프롬프트**: 오리지널 캐릭터 · 브랜드 마스코트용 영문·한글 프롬프트 원클릭 복사. 단일 이미지 3D 복원에 유리하도록 정면 구도, 단순하고 둥근 실루엣, 닫힌 몸체를 요구하고 꼬리 · 날개 · 망토 · 얇은 팔다리 · 떠 있는 부품을 금지해 뒷면 환각을 줄임
- **로컬 3D 복원 (`Stability AI SF3D`)**: 단일 이미지에서 약 3초 만에 1K PBR UV 텍스처 `.glb` 모델 생성
- **표면 후처리 & 스탠드 합성** (GPU 없이 실시간 재적용):
  - `rembg` 알파 외곽선 클리닝(`alpha < 96` 잔여 테두리 제거) 및 소형 내부 구멍 선택 보간
  - **입력 사진 색상 정리**: 입력 사진에서 뽑은 팔레트(Lab k-means)로 텍스처를 소프트 블렌딩(`sigma=14`) + 경계 보존 `bilateralFilter` — 색 틀어짐과 얼룩 노이즈를 줄이면서 그라데이션 유지
  - **뒷면 색 보정**: 사진에 보이지 않는 뒷면의 탁하고 어두운 같은 계열 색을 몸통 색으로 정리
  - 아트토이 PVC / 매트 / 유광 PBR 프리셋, 색감 모드(`Neutral / AgX / ACES` 톤매핑), 채도 조절, 오목부 입체 그늘(KD-tree 기반 AO), 전용 원형 받침대(Display Base) 합성

### 02 · Packaging Boutique
- **6종 실시간 Three.js 3D 패키지**:
  - **향수 보틀**: 사각 유리(두꺼운 크리스탈 바닥) · 원통 · 라운드 아치 / 캡 4종
  - **스프레이 용기**: 캡형 미스트 · 롱 노즐 · 트리거 건 · 로션 펌프 · 세럼 스포이드 5종
  - **제품 박스** (각진 / 둥근 모서리) · **과자 틴케이스** (원형 / 사각) · **카페 종이컵** (리드 3종) · **부티크 쇼핑백** (입체 로프 손잡이)
- **제조 표준 규격 & 커스텀 전환**: `30/50/100ml`, `8/12/16oz`, `mm` 단위 표준 규격 프리셋과 직접 커스텀 슬라이더 분리
- **AI 패턴 · 그림 생성 (`SDXL-Turbo` 디퓨전 모델)**: 한국어 설명을 입력하면 패키지용 이미지를 생성 (릴스 탭과 같은 파이프라인을 공유해 모델을 한 번만 로드)
  - **반복 패턴**: UNet · VAE의 `Conv2d` 패딩을 생성 중에만 `circular`로 바꿔 이음새 없는 타일을 만들고, 끝나면 원래 설정으로 복원
  - **한 장 그림**: 전면 배경 아트워크로 깔고, 직접 올린 로고는 그 위에 그대로 유지
  - 두 모드 동시 생성 가능, 결과는 `.PNG`로 내려받기 가능. 1장 생성 약 5~6초(RTX 3060 Ti, 512×512, 4스텝)
  - 릴스 배경 생성과 동시에 실행돼도 설정이 섞이지 않도록 공유 파이프라인을 `threading.Lock`으로 보호
- **무왜곡 패턴 매핑**: 내장 패턴 4종 및 AI 반복 패턴 타일링(World-Space Box UV 및 원통 둘레 비례 UV 적용)
- **내보내기**: `GLTFExporter` 기반 `.GLB` 3D 파일 다운로드 및 현재 각도 `PNG` 캡처

### 03 · Reels Studio
- **소스 업로드**: Tab 1에서 받은 `.GLB` 또는 제품 이미지(`.PNG` · `.JPG` · `.WEBP`)를 직접 업로드
- **AI 스튜디오 배경 (`SDXL-Turbo`)**: 5종 스튜디오 프리셋 기반 4스텝 고속 배경 생성 (GPU↔CPU 오프로딩으로 8GB VRAM 충돌 방지)
- **3D 턴테이블 합성 & 9:16 MP4 출력**: `.GLB` 모델 360° 회전 렌더링, Pillow 한글 에디토리얼 배너, `imageio-ffmpeg`(`libx264`, `yuv420p`) 기반 `720×1280` 30fps MP4 생성 및 HTML5 `<video>` 즉시 재생

### 공통 · 안정성 & UX
- **입력 검증 (`src/ui/guards.py`)**: 0바이트 · 20MB 초과 · 16px 미만 · 손상/위조 이미지 사전 차단, CMYK · 16비트 등 특이 모드는 RGBA PNG로 자동 정규화, `.GLB` 매직 헤더(`glTF`) 검사
- **드래그앤드롭 즉시 교체**: 파일이 남아 있는 업로드 칸에 새 파일을 놓으면 `×` 없이 바로 교체
- **동시 사용자 안전한 내보내기**: 생성 파일명에 추측 불가능한 랜덤 토큰을 붙이고, 만든 지 1시간이 지난 `.glb` / `.mp4`만 자동 정리(`gr.Blocks(delete_cache=...)`로 업로드 임시 파일도 정리)
- **3개 탭 레이아웃 통일**: 왼쪽 위저드 · 오른쪽 프리뷰 700px 정렬, 공통 빈 스테이지 템플릿, 브라우저 콘솔 에러 · 경고 0건(숨겨진 탭 WebGL 렌더 가드, iframe `allow-same-origin` 제거, PWA manifest)

---

## Experimental (코드 보관 · UI 비활성)

단일 이미지의 뒷면 추정 한계를 개선하기 위해 아래 기능을 구현·실측했으며, 현재 메인 화면에서는 숨겨 두었습니다.

- **SPAR3D 엔진 (`src/spar3d_engine.py`, `vendor/spar3d_repo/`)**: 포인트 클라우드로 뒷면을 먼저 추정한 뒤 메시를 만드는 Stability AI의 SF3D 후속 모델. SF3D와 같은 Windows MSVC-프리 패치 및 저VRAM 모드 적용(RTX 3060 Ti에서 동작 확인)
- **인터랙티브 점 구름 편집기 (`Three.js`)**: 점 구름을 `Shift+드래그` 브러시로 지우기 · 스포이드 · 색칠 · Undo 후 메시만 재생성(약 11초, VRAM 5.6GB)
- **검토 후 제외 — Hunyuan3D-2**: 뒷면 품질 개선 후보로 검토했으나, 모델 라이선스가 대한민국 · EU · 영국 지역 사용을 허용하지 않아 사용하지 않음
- **SF3D 단일 엔진으로 정한 이유**: 512개 희소 점 구름 특성상 넓은 등판에 구멍 · 함몰이 자주 생기고, 점을 지우면 오히려 표면 구멍이 생기며, 생성 30~40초 + 재생성 11초 대비 결과 일관성이 SF3D(약 3초)의 매끈한 닫힌 표면보다 낮았음

---

## Architecture

```mermaid
flowchart LR
    A["Art-Toy / Product Image"] --> B["01 · SF3D Engine<br/>xatlas + OpenCV/CUDA 65K Baker"]
    B --> C["Mesh Polish & Stand<br/>Alpha Clean · PVC PBR · .GLB"]
    A --> D["02 · Packaging Boutique<br/>Three.js 6 Silhouettes · World-Space UV"]
    P["SDXL-Turbo Pattern<br/>Seamless Tile · Front Art"] --> D
    D --> E["GLTFExporter .GLB / PNG"]
    C -.->|".glb 다운로드 → 업로드"| F["03 · Reels Studio<br/>SDXL-Turbo BG + 360° GLB Spin"]
    E -.->|"파일 업로드"| F
    F --> G["9:16 H.264 MP4 Reels"]
```

---

## Project Structure

```text
cubepop/
├── app.py                         # 진입점 (환경 부트스트랩 → create_app → launch)
├── pyproject.toml                 # uv 의존성 (PyTorch CUDA 12.4 인덱스 고정)
├── LICENSE / NOTICE               # MIT (앱 코드) · Stability AI 고지 및 수정 내역
├── run.bat · .env.example
├── assets/
│   ├── fonts/                     # Noto Sans KR (SIL OFL) — 릴스 한글 배너용
│   └── screenshots/               # README 스크린샷
├── examples/                      # 웹 데모 예시 갤러리 (오리지널 캐릭터 .glb + 썸네일 .png)
│   └── patterns/                  #   웹 데모용 AI 패턴 · 그림 예시 4종 (오리지널 도안)
├── scripts/build_space.py         # Hugging Face Space 배포용 파일 묶음(dist/space/) 생성
├── space/                         # Space 전용 README(YAML 설정) · requirements.txt 템플릿
├── src/
│   ├── config.py                  # 경로 상수 · .env 로드 · HF 캐시 · NO_PROXY (1회 실행)
│   ├── sf3d_engine.py             # SF3D 엔진 (약 3초 · 뒷면은 추측)
│   ├── spar3d_engine.py           # [Experimental] SPAR3D 엔진 (포인트 클라우드 뒷면 추정 · 저VRAM 모드)
│   ├── mesh_polish.py             # PBR 마감 · 팔레트 색상 정리 · 뒷면 색 보정 · AO · 피규어 받침대
│   ├── packaging/                 # 02 · AI 패턴 생성
│   │   └── pattern.py             #   SDXL-Turbo 반복 패턴(circular 패딩) · 한 장 그림 · 데모 예시 목록
│   ├── reels/                     # 03 · 릴스 렌더러
│   │   ├── presets.py             #   스튜디오 무드 프리셋 5종
│   │   ├── background.py          #   SDXL-Turbo 공유 파이프라인 · 즉시 절차적 배경 + VRAM 오프로딩
│   │   ├── subject.py             #   이미지 누끼 · .GLB 360° 턴테이블 렌더
│   │   ├── typography.py          #   한글 폰트 로딩 · 중앙 정렬 텍스트
│   │   └── composer.py            #   켄 번즈 · 부유 · 배너 합성 → H.264 MP4
│   ├── viewers/                   # gr.HTML 안에 들어가는 3D 뷰어
│   │   ├── sculpture.py           #   <model-viewer> GLB 라이트박스
│   │   ├── packaging.py           #   Three.js 패키징 스튜디오 조립
│   │   ├── reels.py               #   9:16 MP4 플레이어 스테이지
│   │   ├── pointcloud.py          #   [Experimental] Three.js 점 구름 편집기 조립
│   │   └── templates/             #   HTML · CSS · JS 원본 (패키지 6종은 package_mockup/products/*.js, 편집기는 pointcloud_editor/)
│   └── ui/                        # Gradio UI
│       ├── layout.py              #   헤더 · 탭 3개 · 푸터 · 캐시 자동 정리
│       ├── tabs/                  #   탭별 레이아웃 (sculpture · packaging · reels)
│       ├── handlers/              #   탭별 이벤트 콜백
│       ├── components.py          #   위저드 스테퍼 · 버튼 · 상태 배너 공통 컴포넌트
│       ├── guards.py              #   업로드 파일 · 색상 · 숫자 입력 검증 (사용자 실수 방어)
│       ├── presets.py             #   라벨 → 값 매핑 · 제조 규격 프리셋
│       ├── library.py             #   내보내기 파일 저장(랜덤 토큰 · 1시간 자동 정리) · 이미지 유틸
│       ├── theme.py               #   Gradio 테마
│       └── styles/                #   luxury.css · head.html
├── tests/                         # pytest (입력 검증 · 메시 후처리 · 뷰어 HTML · 앱 조립 · 동시 내보내기 · AI 패턴)
└── vendor/
    ├── sf3d_repo/                 # Windows MSVC-프리 패치된 Stability AI SF3D 코어 (초고속 엔진)
    └── spar3d_repo/               # [Experimental] Windows MSVC-프리 패치된 Stability AI SPAR3D 코어
```

---

## Quick Start (`uv` · Windows 11)

> **사전 준비 (필수)**: `stabilityai/stable-fast-3d`는 승인형(Gated) 모델입니다.  
> 실행 전 [SF3D 모델 페이지](https://huggingface.co/stabilityai/stable-fast-3d)에서 **Stability AI Community License 약관에 동의**하고, Read 권한의 `HF_TOKEN`을 발급받으세요. (Experimental SPAR3D를 쓰려면 [SPAR3D 모델 페이지](https://huggingface.co/stabilityai/stable-point-aware-3d)도 동의 필요)
>
> 기본 설치(`uv sync`)는 **git 없이** 바로 설치됩니다. 실험 기능(SPAR3D)을 함께 쓰려면 `uv sync --extra spar3d`(git 필요)를 사용하세요.

```bash
# 1. 의존성 설치 — Python 3.11 가상환경 + PyTorch CUDA 12.4 빌드까지 자동 설치 (git 불필요)
uv sync

# (선택) 실험 기능 SPAR3D 포함 설치 (git 필요)
uv sync --extra spar3d

# 2. 환경 변수 설정 (.env.example → .env 복사 후 HF_TOKEN 입력)
copy .env.example .env

# 3. 로컬 서버 실행 (http://127.0.0.1:7860)
uv run python app.py      # 또는 run.bat

# 4. 테스트 (pytest)
uv run pytest
```

> `pyproject.toml`의 `[tool.uv.sources]`가 `torch` / `torchvision`을 `download.pytorch.org/whl/cu124` 인덱스로 고정하므로,
> `uv sync`·`uv run`이 CPU 전용 PyPI 빌드로 바꿔 설치하지 않습니다.

---

## Web Demo (Hugging Face Space)

- 배포 주소: <https://huggingface.co/spaces/kimrahui/CubePop>
- Space 설정: Variables `CUBEPOP_DEMO=1`, Secrets `HF_TOKEN`
- 배포 파일 묶음 생성: `uv run python scripts/build_space.py` → `dist/space/`를 `hf upload`로 업로드 (Experimental SPAR3D · 테스트 · 개인 문서는 제외)
- 무료 Space는 한동안 접속이 없으면 잠들며, 처음 열 때 깨어나는 데 1~2분 걸릴 수 있습니다.

---

## License & Attribution

- 본 프로젝트의 애플리케이션 코드(`app.py`, `src/`)는 [MIT License](LICENSE)를 따릅니다.
- `vendor/sf3d_repo/` · `vendor/spar3d_repo/`와 `Stable Fast 3D` · `Stable Point Aware 3D` 모델에는 **Stability AI Community License**가 적용됩니다. **Powered by Stability AI.**
- 런타임에 내려받는 `SDXL-Turbo` 모델은 비상업 라이선스(`sai-nc-community`)이며, 상업적으로 쓰려면 Stability AI 라이선스가 별도로 필요합니다. 본 프로젝트는 비상업 포트폴리오 데모입니다.
- 릴스 배너 폰트 `Noto Sans KR`은 [SIL Open Font License](assets/fonts/OFL.txt)를 따릅니다.
- 저작자 표기 및 수정 내역 전문은 [NOTICE](NOTICE)를 참고하세요.

---

## Key Engineering Notes

- **MSVC-Free Windows 3D Baking**: Visual Studio C++ 빌드툴 없이 구동되도록 `SF3D`의 C++ UV 언래퍼와 텍스처 베이커를 `xatlas` + OpenCV `fillConvexPoly` + PyTorch CUDA 벡터화 무게중심 보간으로 대체 구현
- **8GB VRAM Optimization**: 1K UV 베이킹 시 발생하는 WDDM 시스템 RAM 페이징 병목을 `65,536` 포인트 단위 청크 디코딩으로 해소(추론 90초+ → ~3초)하고, `SF3D`와 `SDXL-Turbo` 간 동적 GPU/CPU 오프로딩 적용
- **Seamless Diffusion Tiles**: 별도 학습 없이 SDXL-Turbo의 `Conv2d` 패딩을 생성 구간에만 `circular`로 전환해 이음새 없는 반복 패턴을 생성하고, `finally`에서 원래 패딩으로 복원해 릴스 배경 생성에 영향이 없도록 분리
- **Aspect-Corrected 3D Pattern UV**: 직육면체(박스·쇼핑백)에는 World-Space UV 정규화를, 곡면(향수병·종이컵·틴케이스)에는 둘레(`2πr`) 비례 독립 UV를 적용해 패턴 늘어남 및 병목 뭉침 방지
- **Input-Palette Texture Cleanup**: 생성 텍스처의 색 틀어짐(검정→청색, 갈색→보라 등)을 입력 사진 팔레트 기준 Lab 소프트 블렌딩으로 보정하고, 하드 양자화 시 생기던 얼룩 경계를 `bilateralFilter`로 방지
- **Browser-Native H.264 Playback**: Windows 환경의 `ffprobe` 미설치 오류를 우회하기 위해 `libx264`(`yuv420p`) 인코딩과 HTML5 `<video>` Base64 플레이어로 외부 바이너리 의존성 제거
