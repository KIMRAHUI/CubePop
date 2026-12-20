"""공개 웹 데모와 로컬 실행을 위한 AI 패턴 프롬프트 안전 필터 및 세션 생성 횟수 제한입니다."""

from __future__ import annotations

import re
import time
from typing import Optional

MAX_PATTERN_PROMPT_LEN = 100
RATE_LIMIT_MAX_CALLS = 5
RATE_LIMIT_WINDOW_SEC = 600  # 10분

# 성적·폭력·혐오 표현 (한국어 부분 일치 — 일반 단어와 겹치지 않도록 구체적 표현 사용)
_BLOCKED_KO_UNSAFE: tuple[str, ...] = (
    "야동", "음란", "포르노", "나체", "누드", "성행위", "성인물", "에로틱",
    "자살", "자해", "살인", "고문", "폭탄", "테러", "마약", "필로폰",
    "혐오", "인종차별", "나치", "히틀러", "전쟁범죄", "피범벅", "잔인한",
)

# 실존 인물·유명 캐릭터·브랜드명 (한국어 부분 일치 — 대리석 '마블', 의류 '원피스' 등 일반어 오탐 배제)
_BLOCKED_KO_IP_AND_PEOPLE: tuple[str, ...] = (
    # 실존 인물·유명인
    "실존 인물", "실존인물", "연예인", "아이돌", "대통령", "정치인",
    "방탄소년단", "블랙핑크", "뉴진스", "아이유", "손흥민", "트럼프", "바이든", "일론 머스크", "테일러 스위프트",
    # 유명 캐릭터·IP
    "피카츄", "포켓몬", "미키마우스", "디즈니", "마블 코믹스", "마블 히어로", "어벤져스",
    "스파이더맨", "아이언맨", "배트맨", "슈퍼맨", "헬로키티", "산리오", "쿠로미", "시나모롤",
    "마이멜로디", "짱구", "도라에몽", "원피스 루피", "밀짚모자 해적단", "나루토", "귀멸의 칼날",
    "지브리", "토토로", "슈퍼마리오", "슈퍼 마리오", "닌텐도", "뽀로로", "카카오프렌즈",
    "춘식이", "라부부", "팝마트", "스누피", "미니언즈", "해리포터", "스타워즈", "바비인형",
    # 유명 브랜드명
    "샤넬", "루이비통", "디올", "구찌", "에르메스", "프라다", "입생로랑", "버버리", "발렌시아가",
    "티파니", "까르띠에", "롤렉스", "나이키", "아디다스", "스타벅스", "코카콜라", "삼성전자",
    "조말론", "딥티크", "바이레도", "이솝", "슈프림", "레고",
)

# 영어 금지어 (단어 경계 기준 매칭 — peanuts/supreme 등 일반 명사·형용사 오탐 방지)
_BLOCKED_EN_TERMS: tuple[str, ...] = (
    # NSFW / violence / hate
    "nsfw", "nude", "naked", "porn", "pornography", "hentai", "erotic", "explicit", "sexual",
    "gore", "bloody", "murder", "kill", "suicide", "self-harm", "torture", "terrorist", "bomb",
    "nazi", "hitler", "racist", "slur", "cocaine", "heroin", "meth", "weapon", "gun",
    # Real people / celebrities
    "celebrity", "politician", "president", "trump", "biden", "obama", "elon musk",
    "taylor swift", "bts", "blackpink", "newjeans", "real person", "face of", "portrait of",
    # Famous characters / IP
    "pikachu", "pokemon", "mickey mouse", "disney", "marvel comics", "marvel hero", "avengers",
    "spider-man", "spiderman", "iron man", "batman", "superman", "hello kitty", "sanrio",
    "kuromi", "cinnamoroll", "my melody", "doraemon", "naruto", "ghibli", "totoro",
    "super mario", "nintendo", "labubu", "pop mart", "popmart", "barbie", "snoopy",
    "peanuts comic", "minions", "harry potter", "star wars",
    # Famous brands
    "chanel", "louis vuitton", "dior", "gucci", "hermes", "prada", "saint laurent", "ysl",
    "burberry", "balenciaga", "tiffany", "cartier", "rolex", "nike", "adidas", "starbucks",
    "coca-cola", "coca cola", "samsung", "jo malone", "diptyque", "byredo", "aesop",
    "supreme brand", "supreme logo", "lego",
)

# 패키지 문맥에서 정상적인 표현은 영어 금지어 검사 전에 예외 처리합니다 (예: bath bomb).
_SAFE_EN_EXCEPTIONS = re.compile(r"\bbath\s+bombs?\b", re.IGNORECASE)

_BLOCKED_EN_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(term) for term in _BLOCKED_EN_TERMS) + r")\b",
    re.IGNORECASE,
)


def validate_pattern_prompt(prompt_text: Optional[str]) -> tuple[bool, str, str]:
    """AI 패턴·그림 프롬프트의 공백, 길이(100자), 안전·저작권 금지어를 검사합니다.

    Returns:
        ``(통과 여부, 모달 제목, 모달 본문 HTML)`` 튜플. 통과 시 제목·본문은 빈 문자열입니다.
    """
    clean = (prompt_text or "").strip()
    if not clean:
        return (
            False,
            "프롬프트를 입력해주세요",
            "원하시는 패턴이나 그림 설명을 입력한 뒤<br/><strong>AI 패턴 · 그림 생성</strong> 버튼을 눌러주세요.",
        )

    if len(clean) > MAX_PATTERN_PROMPT_LEN:
        return (
            False,
            "프롬프트가 너무 깁니다",
            f"패턴·그림 설명은 <strong>최대 {MAX_PATTERN_PROMPT_LEN}자</strong>까지 입력할 수 있습니다."
            f"<br/>(현재 {len(clean)}자)",
        )

    lowered = clean.lower()
    for term in _BLOCKED_KO_UNSAFE:
        if term in lowered:
            return (
                False,
                "허용되지 않는 요청입니다",
                "안전 정책에 따라 성적·폭력·혐오 표현은 생성할 수 없습니다."
                "<br/>패키지용 오리지널 패턴이나 일러스트 설명으로 다시 입력해 주세요.",
            )

    for term in _BLOCKED_KO_IP_AND_PEOPLE:
        if term in lowered:
            return (
                False,
                "허용되지 않는 요청입니다",
                "저작권·초상권 보호를 위해 실존 인물, 유명 캐릭터, 브랜드명은 생성할 수 없습니다."
                "<br/>오리지널 모티프(예: 별무늬, 체크, 보태니컬)로 다시 입력해 주세요.",
            )

    en_target = _SAFE_EN_EXCEPTIONS.sub(" ", clean)
    if _BLOCKED_EN_PATTERN.search(en_target):
        return (
            False,
            "허용되지 않는 요청입니다",
            "안전 및 저작권 정책에 따라 유해 표현이나 실존 인물·유명 캐릭터·브랜드명은 생성할 수 없습니다."
            "<br/>오리지널 패턴·모티프로 다시 입력해 주세요.",
        )

    return True, "", ""


def check_and_record_rate_limit(
    timestamps: Optional[list[float]],
    *,
    now: Optional[float] = None,
    limit: int = RATE_LIMIT_MAX_CALLS,
    window_sec: int = RATE_LIMIT_WINDOW_SEC,
) -> tuple[bool, list[float], int]:
    """세션별 슬라이딩 윈도우 생성 횟수(기본 10분당 5회)를 검사하고 기록합니다.

    Returns:
        ``(허용 여부, 갱신된 타임스탬프 목록, 제한 초과 시 남은 대기 초)``
    """
    current = time.monotonic() if now is None else float(now)
    cutoff = current - float(window_sec)
    recent = [ts for ts in (timestamps or []) if ts > cutoff]

    if len(recent) >= limit:
        wait_sec = max(1, int(window_sec - (current - recent[0])) + 1)
        return False, recent, wait_sec

    return True, [*recent, current], 0
