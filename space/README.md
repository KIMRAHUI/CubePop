---
title: CubePop
emoji: 🧊
colorFrom: yellow
colorTo: gray
sdk: gradio
sdk_version: 5.50.0
app_file: app.py
python_version: "3.11"
pinned: false
license: other
---

# CUBEPOP — Maison de 3D & Packaging Atelier (Web Demo)

> Powered by Stability AI (`Stable Fast 3D`, `SDXL-Turbo`)  
> GitHub: <https://github.com/KIMRAHUI/CubePop>

CubePop의 **Hugging Face Space 웹 데모 버전**입니다.  
로컬 RTX GPU(8GB VRAM) 환경에서는 단일 이미지에서 약 3초 만에 3D 아트토이(`.glb`)를 직접 생성할 수 있으며, 이 웹 데모에서는 아래 기능을 체험할 수 있습니다.

- **01 · 3D Sculpture Atelier (예시 갤러리)**: 미리 생성된 오리지널 3D 피규어를 360° 회전·조명·톤매핑(`Neutral/AgX/ACES`)·채도·오목부 입체 그늘(AO)·받침대 마감 조절 후 `.GLB` 다운로드
- **02 · Packaging Boutique**: 6종 3D 패키지(향수·스프레이·박스·틴케이스·종이컵·쇼핑백) 실시간 커스텀, ZeroGPU 환경에서 `SDXL-Turbo`로 프롬프트 기반 반복 패턴·한 장 그림 직접 생성(처음 생성은 1~2분 소요될 수 있으며 하루 무료 GPU 할당량·세션당 10분 5회 제한 적용) 및 미리 생성한 오리지널 예시 적용, `.GLB` / `PNG` 내보내기
- **03 · Reels Studio**: `.GLB` 또는 이미지를 업로드해 즉시 생성되는 에디토리얼 스튜디오 배경과 한글 배너가 합성된 9:16 홍보영상(`.MP4`) 제작

## Space 환경 변수 설정

이 Space를 복제(Duplicate)해 실행할 때는 **Settings → Variables**에 아래 값을 추가하세요.

- `CUBEPOP_DEMO=1` *(필수 — 웹 데모 모드 활성화)*
- `CUBEPOP_DEMO_ALLOW_AI_PATTERN=1` *(선택 — ZeroGPU 환경에서 패키지 탭 AI 패턴·그림 프롬프트 직접 생성 활성화, 예시 선택과 함께 제공)*
- `CUBEPOP_DEMO_ALLOW_CPU_GEN=1` *(선택 — CPU 직접 3D 생성 허용, 생성에 수 분 소요)*

## 라이선스 및 비상업 데모 고지

- CubePop 애플리케이션 코드는 MIT 라이선스([LICENSE](./LICENSE))를 따릅니다.
- 이 Space는 **비상업 포트폴리오·연구용 데모**입니다. Stability AI 모델(`Stable Fast 3D`, `SDXL-Turbo`) 및 서드파티 자산(Noto Sans KR 등)의 상세 라이선스 고지와 수정 내역은 [NOTICE](./NOTICE)를 참고하세요.
