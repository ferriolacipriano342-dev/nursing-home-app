"""대한민국 장기요양기관 4대 유형별 카멜레온 프로파일 정의 모듈."""

from __future__ import annotations

from typing import Any

FACILITY_NURSING_HOME = "🏥 노인요양시설 (요양원)"
FACILITY_GROUP_HOME = "🏡 노인요양공동생활가정"
FACILITY_DAY_CARE = "🚐 주·야간보호 / 단기보호센터"
FACILITY_HOME_VISIT = "🏠 방문요양 · 방문목욕 · 방문간호"

DEFAULT_FACILITY_NAME = "사랑이 넘치는 요양원"

FACILITY_OPTIONS: list[str] = [
    FACILITY_NURSING_HOME,
    FACILITY_GROUP_HOME,
    FACILITY_DAY_CARE,
    FACILITY_HOME_VISIT,
]

# MASTER_수급자 활성 상태 포괄 집합
ACTIVE_RESIDENT_STATUSES: set[str] = {
    "입소중",
    "이용중",
    "계약중",
    "재원",
    "입소",
    "이용",
    "활성",
}

FACILITY_PROFILES: dict[str, dict[str, Any]] = {
    FACILITY_NURSING_HOME: {
        "code": "nursing_home",
        "mode": "residential",
        "label": FACILITY_NURSING_HOME,
        "short_name": "노인요양시설",
        "default_org_name": "행복한 노인요양원",
        "benefit_type": "시설급여",
        "status_label": "입소중",
        "start_date_label": "입소일",
        "recipient_label": "입소 어르신",
        "director_label": "시설장",
        "care_tab_title": "일일 상태 및 24시간 생활케어 기록",
        "default_eval_care": "E4_급여제공",
        "default_eval_rights": "E3_수급자권리",
        "default_eval_program": "E4_급여제공",
        "default_eval_safety": "E2_환경안전",
        "default_eval_meeting": "E1_기관운영",
        "doc_titles": {
            "LOG_일일상태및케어": "일일 상태변화 및 시설급여 제공 기록지",
            "LOG_프로그램일지": "인지·여가 프로그램 운영일지",
            "LOG_환경안전소독": "시설 환경안전 및 방역·소독 일지",
            "LOG_회의및교육": "직원 회의 및 법정교육 일지",
        },
        "doc_subtitles": {
            "LOG_일일상태및케어": "노인요양시설 장기요양기관 정기평가 기록서식 (시설급여 · 급여제공)",
            "LOG_프로그램일지": "노인요양시설 장기요양기관 정기평가 기록서식 (시설급여 · 프로그램)",
            "LOG_환경안전소독": "노인요양시설 장기요양기관 정기평가 기록서식 (시설급여 · 환경안전)",
            "LOG_회의및교육": "노인요양시설 장기요양기관 정기평가 기록서식 (시설급여 · 기관운영)",
        },
    },
    FACILITY_GROUP_HOME: {
        "code": "group_home",
        "mode": "residential",
        "label": FACILITY_GROUP_HOME,
        "short_name": "노인요양공동생활가정",
        "default_org_name": "따뜻한 노인요양공동생활가정",
        "benefit_type": "시설급여",
        "status_label": "입소중",
        "start_date_label": "입소일",
        "recipient_label": "입소 어르신",
        "director_label": "시설장",
        "care_tab_title": "일일 상태 및 생활케어 기록",
        "default_eval_care": "E4_급여제공",
        "default_eval_rights": "E3_수급자권리",
        "default_eval_program": "E4_급여제공",
        "default_eval_safety": "E2_환경안전",
        "default_eval_meeting": "E1_기관운영",
        "doc_titles": {
            "LOG_일일상태및케어": "일일 상태변화 및 급여제공 기록지",
            "LOG_프로그램일지": "인지·여가 프로그램 운영일지",
            "LOG_환경안전소독": "시설 환경안전 및 방역·소독 일지",
            "LOG_회의및교육": "직원 회의 및 법정교육 일지",
        },
        "doc_subtitles": {
            "LOG_일일상태및케어": "노인요양공동생활가정 장기요양기관 정기평가 기록서식 (시설급여 · 급여제공)",
            "LOG_프로그램일지": "노인요양공동생활가정 장기요양기관 정기평가 기록서식 (시설급여 · 프로그램)",
            "LOG_환경안전소독": "노인요양공동생활가정 장기요양기관 정기평가 기록서식 (시설급여 · 환경안전)",
            "LOG_회의및교육": "노인요양공동생활가정 장기요양기관 정기평가 기록서식 (시설급여 · 기관운영)",
        },
    },
    FACILITY_DAY_CARE: {
        "code": "day_care",
        "mode": "day_care",
        "label": FACILITY_DAY_CARE,
        "short_name": "주·야간보호/단기보호센터",
        "default_org_name": "늘푸른 주·야간보호센터",
        "benefit_type": "재가급여(주·야간/단기보호)",
        "status_label": "이용중",
        "start_date_label": "이용개시일",
        "recipient_label": "이용 어르신",
        "director_label": "시설장",
        "care_tab_title": "주·야간보호 송영·급여제공 기록",
        "default_eval_care": "E4_급여제공(주야간)",
        "default_eval_rights": "E3_수급자권리",
        "default_eval_program": "E4_급여제공(주야간)",
        "default_eval_safety": "E2_환경안전(송영·시설)",
        "default_eval_meeting": "E1_기관운영",
        "doc_titles": {
            "LOG_일일상태및케어": "주·야간보호 급여제공 및 송영·상태변화 기록지",
            "LOG_프로그램일지": "주·야간보호 인지·신체 프로그램 운영일지",
            "LOG_환경안전소독": "센터 환경안전·송영차량 및 방역·소독 일지",
            "LOG_회의및교육": "직원 회의 및 법정교육 일지",
        },
        "doc_subtitles": {
            "LOG_일일상태및케어": "주·야간보호/단기보호 장기요양기관 정기평가 기록서식 (재가급여 · 급여제공)",
            "LOG_프로그램일지": "주·야간보호/단기보호 장기요양기관 정기평가 기록서식 (재가급여 · 프로그램)",
            "LOG_환경안전소독": "주·야간보호/단기보호 장기요양기관 정기평가 기록서식 (재가급여 · 환경안전)",
            "LOG_회의및교육": "주·야간보호/단기보호 장기요양기관 정기평가 기록서식 (재가급여 · 기관운영)",
        },
    },
    FACILITY_HOME_VISIT: {
        "code": "home_visit",
        "mode": "home_visit",
        "label": FACILITY_HOME_VISIT,
        "short_name": "방문요양·목욕·간호센터",
        "default_org_name": "든든한 재가노인복지센터",
        "benefit_type": "재가급여(방문요양·목욕·간호)",
        "status_label": "이용중",
        "start_date_label": "이용개시일",
        "recipient_label": "이용 어르신",
        "director_label": "시설장",
        "care_tab_title": "방문요양·목욕·간호 급여제공 기록",
        "default_eval_care": "E4_급여제공(방문)",
        "default_eval_rights": "E3_수급자권리",
        "default_eval_program": "E4_급여제공(인지방문)",
        "default_eval_safety": "E2_환경안전(방문위생)",
        "default_eval_meeting": "E1_기관운영",
        "doc_titles": {
            "LOG_일일상태및케어": "재가장기요양(방문요양·목욕·간호) 급여제공 기록지",
            "LOG_프로그램일지": "인지활동형 방문 프로그램 운영일지",
            "LOG_환경안전소독": "방문 위생·감염예방 및 안전점검 일지",
            "LOG_회의및교육": "직원 회의 및 사례·법정교육 일지",
        },
        "doc_subtitles": {
            "LOG_일일상태및케어": "재가장기요양기관 정기평가 기록서식 (방문요양·방문목욕·방문간호)",
            "LOG_프로그램일지": "재가장기요양기관 정기평가 기록서식 (인지활동형 방문 프로그램)",
            "LOG_환경안전소독": "재가장기요양기관 정기평가 기록서식 (감염예방 및 안전관리)",
            "LOG_회의및교육": "재가장기요양기관 정기평가 기록서식 (기관운영 및 사례회의)",
        },
    },
}


def get_facility_profile(facility_label: str) -> dict[str, Any]:
    """선택된 기관 유형 라벨에 해당하는 카멜레온 프로파일을 반환합니다."""
    return FACILITY_PROFILES.get(facility_label, FACILITY_PROFILES[FACILITY_GROUP_HOME])


def is_active_resident_status(status_val: Any) -> bool:
    """입소중/이용중/계약중/재원 등 활성 수급자 상태 여부를 유연하게 판별합니다."""
    if status_val is None:
        return False
    text = str(status_val).strip()
    if text in ACTIVE_RESIDENT_STATUSES:
        return True
    return any(tok in text for tok in ("입소중", "이용중", "계약중", "재원"))
