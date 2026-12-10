"""대한민국 장기요양기관 통합 스마트 기록·평가 시스템 (4대 기관 유형 카멜레온 SaaS)."""

from __future__ import annotations

import html
from datetime import date, time, timedelta
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from ai_converter import (
    VISION_PURPOSES,
    analyze_field_photo,
    analyze_resident_health_trend,
    convert_to_official_style,
    generate_guardian_report,
    is_gemini_connected,
    run_mock_audit,
)
from facility_profiles import (
    DEFAULT_FACILITY_NAME,
    FACILITY_GROUP_HOME,
    FACILITY_OPTIONS,
    get_facility_profile,
    is_active_resident_status,
)
from media_widgets import (
    render_camera_and_gallery_widget,
    render_clipboard_copy_button,
    render_voice_input_widget,
)
from print_template import build_a4_print_html, build_audit_report_a4_html
from sheets_client import (
    LOG_SHEET_META,
    PRIMARY_SPREADSHEET_URL,
    SHEET_CARE_LOG,
    SHEET_MEETING_LOG,
    SHEET_PROGRAM_LOG,
    SHEET_SAFETY_LOG,
    SheetsConnectionError,
    append_log_record,
    approve_log_records,
    clear_all_caches,
    find_photos_for_record,
    generate_record_id,
    get_kst_now,
    load_log_sheet,
    load_residents,
    load_staff,
    save_uploaded_photo,
)

st.set_page_config(
    page_title="노인요양기관 스마트평가시스템",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROLE_STAFF = "👤 담당자 (현장 기록·조회)"
ROLE_DIRECTOR = "👑 시설장 (전체 관리·최종 결재)"

MEAL_OPTIONS = ["전량", "1/2이상", "1/2미만", "거부"]
EXCRETION_OPTIONS = ["정상", "변비", "설사", "기저귀교체"]
RESIDENTIAL_CARE_CHECKS = [
    "체위변경(2시간 간격)",
    "낙상예방 침상난간·보행지원",
    "구강·위생관리",
    "활력징후 측정",
    "투약지원",
]
DAYCARE_RIDE_OPTIONS = ["기관 송영", "보호자 직접송영", "단기보호 재원"]
DAYCARE_REACTION_OPTIONS = ["적극 참여", "보통 참여", "소극적·관찰", "휴식·미참여"]
VISIT_BENEFIT_OPTIONS = ["방문요양", "방문목욕", "방문간호"]
VISIT_SUPPORT_AREAS = [
    "신체활동지원",
    "인지활동지원",
    "일상생활지원",
    "정서지원",
    "방문목욕(전신·부분)",
    "방문간호처치(활력징후·욕창·투약)",
]

PROGRAM_DOMAIN_OPTIONS = ["인지기능", "신체기능", "여가활동", "정서지원", "사회적응", "기타"]
SAFETY_TYPE_OPTIONS = ["소방안전", "방역소독", "시설안전", "송영차량안전", "급식위생", "감염예방", "기타"]
SAFETY_STATUS_OPTIONS = ["양호", "조치필요", "긴급보수"]
MEETING_TYPE_OPTIONS = ["법정의무교육", "직원회의", "사례회의", "직무교육", "보호자간담회", "기타"]


def _get_log_select_map(profile: dict[str, Any]) -> dict[str, str]:
    """기관 유형에 맞춘 4대 평가일지 선택 라벨 매핑을 반환합니다."""
    care_label = f"🩺 ① {profile['care_tab_title']}"
    return {
        care_label: SHEET_CARE_LOG,
        "🎨 ② 프로그램 운영일지": SHEET_PROGRAM_LOG,
        "🛡️ ③ 환경안전·소독 일지": SHEET_SAFETY_LOG,
        "📚 ④ 회의 및 교육 일지": SHEET_MEETING_LOG,
    }


def inject_premium_css() -> None:
    """딥 네이비(#1E3A5F) + 세이지 그린(#0F766E) + 50~60대 고대비 프리미엄 SaaS CSS."""
    st.markdown(
        """
        <style>
        @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');

        html, body, [class*="css"] {
            font-family: 'Pretendard', 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif !important;
        }

        .stApp {
            background-color: #F4F7FA;
        }

        .block-container {
            max-width: 1180px;
            padding-top: 1rem !important;
            padding-bottom: 3.5rem !important;
        }

        /* 고급 중앙 정렬 메인 헤더 배너 */
        .saas-header {
            position: relative;
            background: linear-gradient(135deg, #0F172A 0%, #1E3A5F 55%, #0F766E 100%);
            color: #FFFFFF;
            padding: 2.05rem 1.8rem 1.85rem 1.8rem;
            border-radius: 20px;
            margin-bottom: 1.2rem;
            box-shadow: 0 14px 32px rgba(15, 23, 42, 0.22);
            text-align: center;
            border-top: 2px solid rgba(52, 211, 153, 0.55);
            border-bottom: 3.5px solid #D4AF37;
            overflow: hidden;
        }
        .saas-header-time {
            position: absolute;
            top: 12px;
            right: 18px;
            font-size: 0.78rem;
            font-weight: 500;
            color: rgba(226, 232, 240, 0.72);
            letter-spacing: 0.02em;
        }
        .saas-header-title {
            margin: 0;
            font-size: clamp(1.35rem, 2.4vw, 2.1rem) !important;
            font-weight: 900 !important;
            color: #FFFFFF !important;
            letter-spacing: 0.015em;
            line-height: 1.25;
            text-align: center;
            text-shadow: 0 2px 10px rgba(15, 23, 42, 0.35);
            white-space: nowrap;
        }
        .saas-header-org {
            margin: 0.55rem 0 0 0;
            font-size: 1.26rem;
            font-weight: 700;
            color: #E2F8F0;
            letter-spacing: 0.04em;
            text-align: center;
        }

        /* 전문가급 3개 메인 네비게이션 탭 */
        .stTabs [data-baseweb="tab-list"] {
            gap: 10px;
            background: #FFFFFF;
            border: 1.5px solid #CBD5E1;
            padding: 8px;
            border-radius: 16px;
            margin-bottom: 1.35rem;
            box-shadow: 0 4px 16px rgba(15, 23, 42, 0.06);
        }
        .stTabs [data-baseweb="tab-highlight"] {
            display: none !important;
        }
        .stTabs [data-baseweb="tab-border"] {
            display: none !important;
        }
        .stTabs [data-baseweb="tab"] {
            flex: 1;
            justify-content: center;
            min-height: 56px;
            border-radius: 12px;
            font-size: 0.98rem !important;
            font-weight: 700 !important;
            color: #1E293B !important;
            background: #F8FAFC !important;
            border: 1px solid #E2E8F0 !important;
            padding: 10px 10px !important;
            transition: all 0.18s ease;
        }
        .stTabs [data-baseweb="tab"]:hover {
            background: #EFF6FF !important;
            color: #1E3A5F !important;
            border-color: #93C5FD !important;
        }
        .stTabs [data-baseweb="tab"] p {
            font-size: 0.98rem !important;
            font-weight: 700 !important;
            color: inherit !important;
        }
        .stTabs [data-baseweb="tab"]:nth-child(4) {
            background: linear-gradient(135deg, #EEF2FF 0%, #ECFDF5 100%) !important;
            border-color: #A5B4FC !important;
            color: #312E81 !important;
        }
        .stTabs [aria-selected="true"] {
            background: linear-gradient(135deg, #1E3A5F 0%, #0F766E 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-bottom: 4px solid #34D399 !important;
            box-shadow: 0 6px 18px rgba(15, 118, 110, 0.30) !important;
        }
        .stTabs [aria-selected="true"]:nth-child(4) {
            background: linear-gradient(135deg, #312E81 0%, #0F766E 100%) !important;
            border-bottom: 4px solid #34D399 !important;
            box-shadow: 0 6px 18px rgba(49, 46, 129, 0.34) !important;
        }
        .stTabs [aria-selected="true"] p {
            color: #FFFFFF !important;
            font-weight: 800 !important;
        }

        /* AI 모의감사 신호등 카드 */
        .audit-score-hero {
            background: linear-gradient(135deg, #1E1B4B 0%, #1E3A5F 55%, #0F766E 100%);
            color: #FFFFFF;
            border-radius: 18px;
            padding: 1.4rem 1.7rem;
            margin: 0.8rem 0 1.1rem 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 16px;
            box-shadow: 0 10px 24px rgba(30, 27, 75, 0.22);
        }
        .audit-score-num {
            font-size: 2.5rem;
            font-weight: 900;
            color: #6EE7B7;
            line-height: 1.1;
        }
        .audit-card-red {
            background: #FEF2F2; border: 1.5px solid #FCA5A5; border-left: 6px solid #DC2626;
            border-radius: 12px; padding: 0.9rem 1.1rem; margin-bottom: 0.65rem;
        }
        .audit-card-amber {
            background: #FFFBEB; border: 1.5px solid #FCD34D; border-left: 6px solid #D97706;
            border-radius: 12px; padding: 0.9rem 1.1rem; margin-bottom: 0.65rem;
        }
        .audit-card-green {
            background: #ECFDF5; border: 1.5px solid #6EE7B7; border-left: 6px solid #059669;
            border-radius: 12px; padding: 0.85rem 1.1rem; margin-bottom: 0.55rem;
        }

        /* 사이드바 스타일 고도화 */
        section[data-testid="stSidebar"] {
            background: #FFFFFF;
            border-right: 1px solid #E2E8F0;
        }
        .sb-section-title {
            font-size: 0.92rem;
            font-weight: 800;
            color: #1E3A5F;
            letter-spacing: 0.02em;
            margin: 0.65rem 0 0.45rem 0;
            padding-bottom: 0.3rem;
            border-bottom: 2px solid #E2E8F0;
        }
        .sb-role-badge {
            padding: 0.55rem 0.8rem;
            border-radius: 10px;
            font-size: 0.88rem;
            font-weight: 700;
            margin-top: 0.4rem;
            line-height: 1.45;
        }
        .sb-role-badge.director {
            background: #ECFDF5;
            border: 1.5px solid #34D399;
            color: #065F46;
        }
        .sb-role-badge.staff {
            background: #F1F5F9;
            border: 1.5px solid #CBD5E1;
            color: #334155;
        }
        .lock-banner {
            background: #F8FAFC;
            border: 1.5px dashed #94A3B8;
            border-radius: 14px;
            padding: 1rem 1.2rem;
            color: #334155;
            font-size: 1rem;
            font-weight: 700;
            margin-bottom: 0.8rem;
        }

        /* KPI 카드 */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 14px;
            margin-bottom: 1.25rem;
        }
        .kpi-card {
            background: #FFFFFF;
            border-radius: 16px;
            padding: 1.15rem 1.25rem;
            border: 1px solid #E2E8F0;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
            position: relative;
            overflow: hidden;
        }
        .kpi-card::before {
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 4px;
            background: #1E3A5F;
        }
        .kpi-card.teal::before { background: #0F766E; }
        .kpi-card.amber::before { background: #D97706; }
        .kpi-card.red::before { background: #DC2626; }
        .kpi-label {
            font-size: 0.96rem;
            font-weight: 700;
            color: #475569;
            margin-bottom: 0.35rem;
        }
        .kpi-value {
            font-size: 2rem;
            font-weight: 900;
            color: #0F172A;
            line-height: 1.15;
        }
        .kpi-sub {
            margin-top: 0.35rem;
            font-size: 0.87rem;
            color: #64748B;
            font-weight: 600;
        }

        /* 화이트 카드 컨테이너 */
        .saas-card {
            background: #FFFFFF;
            border-radius: 16px;
            padding: 1.15rem 1.3rem;
            border: 1px solid #E2E8F0;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
            margin-bottom: 1rem;
        }
        .section-heading {
            font-size: 1.18rem;
            font-weight: 800;
            color: #1E3A5F;
            margin: 0.7rem 0 0.65rem 0;
            padding-left: 12px;
            border-left: 5px solid #0F766E;
        }
        .mode-pill {
            display: inline-block;
            background: #E0F2FE;
            color: #075985;
            border: 1px solid #7DD3FC;
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 0.92rem;
            font-weight: 800;
            margin-bottom: 0.5rem;
        }

        /* 만료 경보 카드 */
        .alarm-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            background: #FFFFFF;
            border: 1.5px solid #E2E8F0;
            border-left: 6px solid #DC2626;
            border-radius: 12px;
            padding: 0.85rem 1.1rem;
            margin-bottom: 0.6rem;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
        }
        .alarm-row.soon {
            border-left-color: #D97706;
            background: #FFFDF7;
        }
        .alarm-main {
            font-size: 1.04rem;
            font-weight: 700;
            color: #0F172A;
        }
        .alarm-meta {
            font-size: 0.92rem;
            color: #475569;
            font-weight: 600;
        }
        .badge-overdue {
            background: #DC2626;
            color: #FFFFFF;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 0.88rem;
            font-weight: 800;
        }
        .badge-soon {
            background: #D97706;
            color: #FFFFFF;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 0.88rem;
            font-weight: 800;
        }

        /* 어르신 주의사항 경고 배너 */
        .caution-banner {
            background: #FFFBEB;
            border: 2px solid #F59E0B;
            border-left: 10px solid #DC2626;
            border-radius: 14px;
            padding: 1rem 1.25rem;
            margin: 0.55rem 0 1.05rem 0;
            box-shadow: 0 4px 12px rgba(217, 119, 6, 0.12);
        }
        .caution-title {
            font-size: 1.12rem;
            font-weight: 800;
            color: #991B1B;
            margin-bottom: 0.3rem;
        }
        .caution-body {
            font-size: 1.14rem;
            font-weight: 700;
            color: #1E293B;
            line-height: 1.5;
        }
        .caution-sub {
            margin-top: 0.35rem;
            font-size: 0.94rem;
            color: #475569;
            font-weight: 600;
        }

        /* 입력 라벨 & 위젯 크게 (50~60대 친화) */
        label, .stSelectbox label, .stMultiSelect label, .stRadio > label,
        .stTextArea label, .stTextInput label, .stDateInput label, .stTimeInput label {
            font-size: 1.06rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
            margin-bottom: 0.28rem !important;
        }

        div[data-baseweb="select"] > div,
        input[type="text"], input[type="date"], input[type="time"] {
            min-height: 48px !important;
            font-size: 1.06rem !important;
            border-radius: 12px !important;
            border: 1.5px solid #CBD5E1 !important;
            background-color: #FFFFFF !important;
        }

        textarea {
            font-size: 1.08rem !important;
            line-height: 1.6 !important;
            border-radius: 12px !important;
            border: 1.5px solid #CBD5E1 !important;
            padding: 13px !important;
            background-color: #FFFFFF !important;
        }

        /* 라디오 버튼을 대형 터치 카드형으로 스타일링 */
        div[role="radiogroup"] {
            display: flex !important;
            flex-wrap: wrap !important;
            gap: 10px !important;
        }
        div[role="radiogroup"] label {
            background: #FFFFFF !important;
            border: 2px solid #CBD5E1 !important;
            border-radius: 12px !important;
            padding: 11px 16px !important;
            min-height: 50px !important;
            min-width: 110px !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            cursor: pointer !important;
            transition: all 0.15s ease;
            box-shadow: 0 2px 5px rgba(15, 23, 42, 0.04);
        }
        div[role="radiogroup"] label:has(input:checked) {
            background: #F0FDFA !important;
            border-color: #0F766E !important;
            box-shadow: 0 0 0 2.5px rgba(15, 118, 110, 0.22);
        }
        div[role="radiogroup"] label p {
            font-size: 1.05rem !important;
            font-weight: 800 !important;
            color: #0F172A !important;
        }

        /* 체크박스 크게 */
        .stCheckbox {
            background: #FFFFFF;
            border: 1.5px solid #CBD5E1;
            border-radius: 12px;
            padding: 11px 15px;
        }
        .stCheckbox label p {
            font-size: 1.05rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
        }

        /* 액션 버튼 */
        .stButton > button {
            min-height: 54px !important;
            font-size: 1.1rem !important;
            font-weight: 800 !important;
            border-radius: 13px !important;
            padding: 0.65rem 1.3rem !important;
        }
        .stDownloadButton > button {
            min-height: 54px !important;
            font-size: 1.04rem !important;
            font-weight: 700 !important;
            border-radius: 13px !important;
        }

        /* 모바일 대응 */
        @media (max-width: 768px) {
            .kpi-grid {
                grid-template-columns: repeat(2, 1fr);
            }
            .saas-header {
                padding: 1.75rem 1.1rem 1.45rem 1.1rem;
            }
            .saas-header-title {
                font-size: 1.48rem !important;
            }
            .saas-header-org {
                font-size: 1.08rem;
            }
            .stTabs [data-baseweb="tab"] {
                font-size: 0.92rem !important;
                min-height: 48px;
                padding: 8px 6px !important;
            }
            div[role="radiogroup"] label {
                flex: 1 1 44% !important;
                min-width: 0 !important;
                padding: 10px 8px !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _get_director_pin() -> str:
    """st.secrets['DIRECTOR_PIN']이 있으면 사용하고, 없으면 기본 PIN '0000'을 반환합니다."""
    try:
        pin = st.secrets.get("DIRECTOR_PIN")
        if pin is not None and str(pin).strip():
            return str(pin).strip()
    except Exception:
        pass
    return "0000"


def _init_facility_state() -> None:
    """기관 유형, 기관명, 권한 세션 상태를 초기화합니다."""
    if "facility_type" not in st.session_state:
        st.session_state["facility_type"] = FACILITY_GROUP_HOME
    if "facility_name" not in st.session_state:
        st.session_state["facility_name"] = DEFAULT_FACILITY_NAME
    if "selected_role" not in st.session_state:
        st.session_state["selected_role"] = ROLE_STAFF
    if "director_authenticated" not in st.session_state:
        st.session_state["director_authenticated"] = False


def render_sidebar_control_center(
    staff_df: pd.DataFrame,
) -> tuple[str, dict[str, Any], bool, str]:
    """왼쪽 사이드바 통합 제어센터를 렌더링하고 (기관명, 프로파일, 시설장여부, 접속자코드)를 반환합니다."""
    _init_facility_state()

    active_stf = (
        staff_df[staff_df["재직상태"].astype(str).str.strip() == "재직"].copy()
        if not staff_df.empty
        else pd.DataFrame()
    )
    staff_codes = (
        [c for c in active_stf["종사자코드"].astype(str).str.strip().tolist() if c]
        if not active_stf.empty
        else []
    )
    staff_role_map = (
        dict(
            zip(
                active_stf["종사자코드"].astype(str).str.strip(),
                active_stf["직종"].astype(str).str.strip(),
            )
        )
        if not active_stf.empty
        else {}
    )

    def fmt_staff(code: str) -> str:
        role = staff_role_map.get(code, "")
        return f"{code} ({role})" if role else code

    with st.sidebar:
        # 1) 기관 기본 설정
        st.markdown('<div class="sb-section-title">🏢 1. 기관 기본 설정</div>', unsafe_allow_html=True)
        selected_type = st.selectbox(
            "기관 유형 선택",
            options=FACILITY_OPTIONS,
            index=FACILITY_OPTIONS.index(st.session_state["facility_type"])
            if st.session_state["facility_type"] in FACILITY_OPTIONS
            else 1,
            key="sb_facility_type",
        )
        st.session_state["facility_type"] = selected_type

        org_name_input = st.text_input(
            "기관명 입력",
            value=st.session_state["facility_name"],
            placeholder="사랑이 넘치는 요양원",
            key="sb_facility_name",
        )
        clean_org_name = org_name_input.strip() or DEFAULT_FACILITY_NAME
        st.session_state["facility_name"] = clean_org_name

        # 2) 접속 권한 및 담당자/시설장 전환
        st.markdown('<div class="sb-section-title">🔐 2. 접속 권한 및 사용자</div>', unsafe_allow_html=True)
        if staff_codes:
            current_user = st.selectbox(
                "접속자 선택 (재직 종사자)",
                options=staff_codes,
                format_func=fmt_staff,
                key="sb_current_user",
            )
        else:
            current_user = ""
            st.caption("등록된 재직 종사자가 없습니다.")

        chosen_role = st.radio(
            "접속 권한 선택",
            options=[ROLE_STAFF, ROLE_DIRECTOR],
            key="sb_role_selector",
        )
        st.session_state["selected_role"] = chosen_role

        is_director = False
        if chosen_role == ROLE_DIRECTOR:
            if st.session_state.get("director_authenticated", False):
                is_director = True
                st.markdown(
                    '<div class="sb-role-badge director">👑 시설장 권한 활성화됨<br/>전체 기록 조회 · 원클릭 결재 · 마스터 시트 접근 가능</div>',
                    unsafe_allow_html=True,
                )
                if st.button("🔒 시설장 권한 잠금", key="sb_lock_director", use_container_width=True):
                    st.session_state["director_authenticated"] = False
                    st.rerun()
            else:
                expected_pin = _get_director_pin()
                pin_input = st.text_input(
                    "시설장 관리자 PIN 입력",
                    type="password",
                    placeholder="기본 PIN: 0000",
                    key="sb_director_pin_input",
                )
                if st.button("🔓 시설장 권한 인증", type="primary", key="sb_verify_pin", use_container_width=True):
                    if pin_input.strip() == expected_pin:
                        st.session_state["director_authenticated"] = True
                        st.rerun()
                    else:
                        st.error("PIN 번호가 일치하지 않습니다.")
                st.caption("💡 기본 PIN: `0000` (Streamlit Secrets의 `DIRECTOR_PIN`으로 변경 가능)")
        else:
            st.markdown(
                '<div class="sb-role-badge staff">👤 담당자 권한 모드<br/>현장 4종 일지 기록 · 본인 기록 조회 및 초안 출력 가능</div>',
                unsafe_allow_html=True,
            )

        # 3) 구글 마스터 시트 바로가기
        st.markdown('<div class="sb-section-title">📊 3. 구글 마스터 시트</div>', unsafe_allow_html=True)
        if is_director:
            st.link_button(
                "📊 구글 마스터 시트 열기",
                url=PRIMARY_SPREADSHEET_URL,
                type="primary",
                use_container_width=True,
            )
            st.caption("✅ 시설장 권한: 전체 6개 시트 직접 열람·편집 가능")
        else:
            st.markdown(
                '<div class="sb-role-badge staff">🛡️ 담당자 권한 범위 안내<br/>마스터 시트 직접 편집은 <strong>시설장 전용</strong>입니다. 현장 입력은 본 화면의 2번 탭을 이용해 주세요.</div>',
                unsafe_allow_html=True,
            )

        # 4) 제미나이 AI 엔진 설정 및 연결 상태 배지
        st.markdown('<div class="sb-section-title">🤖 4. AI 엔진 설정</div>', unsafe_allow_html=True)
        ai_ok, ai_source = is_gemini_connected()
        if ai_ok:
            st.markdown(
                f'<div class="sb-role-badge director">🟢 Gemini AI 연결됨<br/><span style="font-weight:500;">모델: gemini-2.5-flash ({html.escape(ai_source)})</span></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="sb-role-badge staff" style="background:#FFFBEB; border-color:#FCD34D; color:#92400E;">🟡 API 키 미설정 - 기본 보정 모드<br/><span style="font-weight:500;">표준 요양 문체·규칙 엔진으로 안전 작동 중</span></div>',
                unsafe_allow_html=True,
            )

        if is_director:
            with st.expander("🔑 Gemini API 키 임시 설정 (시설장 전용)"):
                key_input = st.text_input(
                    "GEMINI_API_KEY",
                    type="password",
                    value=st.session_state.get("runtime_gemini_api_key", ""),
                    placeholder="AIza...",
                    key="sb_gemini_key_input",
                )
                k1, k2 = st.columns(2)
                with k1:
                    if st.button("적용", key="sb_apply_gemini_key", use_container_width=True):
                        st.session_state["runtime_gemini_api_key"] = key_input.strip()
                        st.rerun()
                with k2:
                    if st.button("초기화", key="sb_clear_gemini_key", use_container_width=True):
                        st.session_state["runtime_gemini_api_key"] = ""
                        st.rerun()
                st.caption("Streamlit Cloud Secrets에 등록하면 영구 적용됩니다.")

    return clean_org_name, get_facility_profile(selected_type), is_director, current_user


def render_luxury_header(org_name: str) -> None:
    """중앙 정렬 메인 제목 + 순수 기관명 + 우측 최소 시각 표시 헤더 배너."""
    now_str = get_kst_now().strftime("%Y.%m.%d %H:%M KST")
    st.markdown(
        f"""
        <div class="saas-header">
            <div class="saas-header-time">{now_str}</div>
            <h1 class="saas-header-title">노인요양기관 스마트평가시스템</h1>
            <div class="saas-header-org">{html.escape(org_name)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_connection_error(err: SheetsConnectionError) -> None:
    st.error(f"### ⚠️ 구글 시트 연결 확인이 필요합니다\n\n{err}")
    if st.button("🔄 구글 시트 다시 연결하기", type="primary"):
        clear_all_caches()
        st.rerun()


def _collect_expiry_alerts(
    residents_df: pd.DataFrame,
    staff_df: pd.DataFrame,
    today: date,
    profile: dict[str, Any],
) -> list[dict[str, Any]]:
    """MASTER_수급자 / MASTER_종사자의 법정 도래일·만료일을 오늘과 비교해 경보 리스트 생성."""
    alerts: list[dict[str, Any]] = []

    def check_date(
        category: str,
        target_name: str,
        sub_info: str,
        item_name: str,
        raw_date: Any,
    ) -> None:
        if raw_date is None or str(raw_date).strip() == "":
            return
        parsed = pd.to_datetime(str(raw_date).strip(), errors="coerce")
        if pd.isna(parsed):
            return
        due_date = parsed.date()
        delta = (due_date - today).days
        if delta <= 30:
            alerts.append(
                {
                    "구분": category,
                    "대상자": target_name,
                    "세부정보": sub_info,
                    "항목": item_name,
                    "만료일": due_date.strftime("%Y-%m-%d"),
                    "남은일수": delta,
                    "상태": "기한초과" if delta < 0 else "임박(D-30)",
                }
            )

    # 1) 활성 수급자 (입소중/이용중/계약중/재원 포괄)
    if not residents_df.empty:
        active_res = residents_df[residents_df["상태"].apply(is_active_resident_status)]
        for _, row in active_res.iterrows():
            code = str(row.get("수급자코드", "")).strip()
            grade = str(row.get("등급", "")).strip()
            check_date(profile["recipient_label"], code, grade, "욕구사정 도래일", row.get("욕구사정_도래일"))
            check_date(profile["recipient_label"], code, grade, "급여제공계획 도래일", row.get("급여계획_도래일"))

    # 2) 재직 종사자
    if not staff_df.empty:
        active_stf = staff_df[staff_df["재직상태"].astype(str).str.strip() == "재직"]
        for _, row in active_stf.iterrows():
            code = str(row.get("종사자코드", "")).strip()
            role = str(row.get("직종", "")).strip()
            check_date("종사자", code, role, "법정의무교육 만료일", row.get("법정교육_만료일"))
            check_date("종사자", code, role, "건강검진 만료일", row.get("건강검진_만료일"))

    alerts.sort(key=lambda x: x["남은일수"])
    return alerts


def _save_attached_photos(photos: list[Any] | None, record_id: str) -> list[str]:
    """첨부/촬영된 사진 목록을 uploaded_photos/에 압축 저장하고 상대 경로 목록을 반환합니다."""
    if not photos:
        return []
    return [save_uploaded_photo(f_obj, record_id, index=idx) for idx, f_obj in enumerate(photos, start=1)]


# ==============================================================================
# TAB 1: 통합 현황 & 법정 기한 경보 대시보드
# ==============================================================================
def render_tab_dashboard(
    residents_df: pd.DataFrame,
    staff_df: pd.DataFrame,
    all_logs: dict[str, pd.DataFrame],
    profile: dict[str, Any],
) -> None:
    today_kst = get_kst_now().date()

    top_c1, top_c2 = st.columns([4, 1])
    with top_c1:
        st.markdown(
            f'<div class="section-heading">📊 {html.escape(profile["short_name"])} 오늘의 전자문서 및 결재 현황</div>',
            unsafe_allow_html=True,
        )
    with top_c2:
        if st.button("🔄 현황 새로고침", key="dash_refresh", use_container_width=True):
            clear_all_caches()
            st.rerun()

    today_counts: dict[str, int] = {}
    pending_counts: dict[str, int] = {}
    total_today = 0
    total_pending = 0
    total_records = 0

    for sheet_name, df in all_logs.items():
        total_records += len(df)
        t_cnt = int((df["_기준일자"] == today_kst).sum()) if (not df.empty and "_기준일자" in df.columns) else 0
        p_cnt = int((df["결재상태"].astype(str).str.strip() == "대기").sum()) if (not df.empty and "결재상태" in df.columns) else 0
        today_counts[sheet_name] = t_cnt
        pending_counts[sheet_name] = p_cnt
        total_today += t_cnt
        total_pending += p_cnt

    alerts = _collect_expiry_alerts(residents_df, staff_df, today_kst, profile)
    overdue_alerts = [a for a in alerts if a["남은일수"] < 0]
    soon_alerts = [a for a in alerts if 0 <= a["남은일수"] <= 30]

    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card teal">
                <div class="kpi-label">📝 오늘 작성된 4대 평가일지</div>
                <div class="kpi-value">{total_today}건</div>
                <div class="kpi-sub">전체 누적 기록 {total_records}건</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">⏳ 시설장 미결재 (대기)</div>
                <div class="kpi-value">{total_pending}건</div>
                <div class="kpi-sub">3번 탭에서 원클릭 승인 가능</div>
            </div>
            <div class="kpi-card red">
                <div class="kpi-label">🚨 법정 기한 초과</div>
                <div class="kpi-value" style="color:#DC2626;">{len(overdue_alerts)}건</div>
                <div class="kpi-sub">즉시 갱신·평가 조치 필요</div>
            </div>
            <div class="kpi-card amber">
                <div class="kpi-label">⏰ D-30 이내 만료 임박</div>
                <div class="kpi-value" style="color:#D97706;">{len(soon_alerts)}건</div>
                <div class="kpi-sub">사전 일정 점검 대상</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-heading">🗂️ 4대 평가일지별 오늘 작성 · 미결재 현황</div>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    for col, sheet_name in zip(
        [c1, c2, c3, c4],
        [SHEET_CARE_LOG, SHEET_PROGRAM_LOG, SHEET_SAFETY_LOG, SHEET_MEETING_LOG],
    ):
        meta = LOG_SHEET_META[sheet_name]
        card_title = profile["care_tab_title"] if sheet_name == SHEET_CARE_LOG else meta["label"]
        with col:
            st.markdown(
                f"""
                <div class="saas-card" style="padding:1rem 1.1rem; margin-bottom:0.5rem;">
                    <div style="font-size:1rem; font-weight:800; color:#1E3A5F;">
                        {meta['icon']} {html.escape(card_title)}
                    </div>
                    <div style="margin-top:0.5rem; font-size:0.96rem; color:#334155;">
                        오늘 작성: <strong style="color:#0F766E;">{today_counts[sheet_name]}건</strong> &nbsp;|&nbsp;
                        미결재: <strong style="color:#DC2626;">{pending_counts[sheet_name]}건</strong>
                    </div>
                    <div style="margin-top:0.25rem; font-size:0.85rem; color:#64748B;">
                        누적 총 {len(all_logs[sheet_name])}건
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown(
        '<div class="section-heading">🚨 법정 기한 자동 경보 (욕구사정 · 급여계획 · 법정교육 · 건강검진)</div>',
        unsafe_allow_html=True,
    )

    if not alerts:
        st.success("✅ 현재 기한이 초과되었거나 30일 이내 만료 예정인 수급자·종사자 항목이 없습니다!")
    else:
        for item in alerts:
            delta = item["남은일수"]
            if delta < 0:
                badge_html = f'<span class="badge-overdue">기한 초과 (D+{abs(delta)})</span>'
                row_cls = "alarm-row"
            elif delta == 0:
                badge_html = '<span class="badge-overdue">오늘 만료 (D-Day)</span>'
                row_cls = "alarm-row"
            else:
                badge_html = f'<span class="badge-soon">D-{delta} 임박</span>'
                row_cls = "alarm-row soon"

            sub_txt = f" ({html.escape(item['세부정보'])})" if item["세부정보"] else ""
            st.markdown(
                f"""
                <div class="{row_cls}">
                    <div>
                        <div class="alarm-main">
                            [{html.escape(item['구분'])}] {html.escape(item['대상자'])}{sub_txt} — {html.escape(item['항목'])}
                        </div>
                        <div class="alarm-meta">예정/만료일: {html.escape(item['만료일'])}</div>
                    </div>
                    <div>{badge_html}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    active_res_cnt = (
        int(residents_df["상태"].apply(is_active_resident_status).sum())
        if not residents_df.empty
        else 0
    )
    active_stf_cnt = (
        int((staff_df["재직상태"].astype(str).str.strip() == "재직").sum())
        if not staff_df.empty
        else 0
    )
    st.caption(
        f"📌 마스터 기준: {profile['status_label']} 수급자 **{active_res_cnt}명** · 재직 종사자 **{active_stf_cnt}명** · 기준일 {today_kst.strftime('%Y-%m-%d')} (KST)"
    )


# ==============================================================================
# TAB 2: 현장 스마트 기록 (기관 유형별 맞춤 폼 + 실시간 음성 + 프리미엄 카메라)
# ==============================================================================
def render_tab_smart_input(
    residents_df: pd.DataFrame,
    staff_df: pd.DataFrame,
    facility_name: str,
    profile: dict[str, Any],
    current_user: str = "",
) -> None:
    last_saved = st.session_state.pop("last_saved_info", None)
    if last_saved:
        st.success(
            f"✅ **{last_saved['log_label']} 저장이 완료되었습니다!**\n\n"
            f"- **기록ID**: `{last_saved['record_id']}`\n"
            f"- **저장 시각/일자**: {last_saved['date_str']}\n"
            f"- **평가영역코드**: `{last_saved['eval_code']}` | **결재상태**: `대기`"
            + (
                f"\n- **첨부 사진**: 📸 {last_saved['photo_count']}장 저장 완료 (A4 사진대지 자동 반영)"
                if last_saved.get("photo_count", 0) > 0
                else ""
            )
        )

    active_res = (
        residents_df[residents_df["상태"].apply(is_active_resident_status)].copy()
        if not residents_df.empty
        else pd.DataFrame()
    )
    resident_codes = (
        [c for c in active_res["수급자코드"].astype(str).str.strip().tolist() if c]
        if not active_res.empty
        else []
    )

    active_stf = (
        staff_df[staff_df["재직상태"].astype(str).str.strip() == "재직"].copy()
        if not staff_df.empty
        else pd.DataFrame()
    )
    staff_codes = (
        [c for c in active_stf["종사자코드"].astype(str).str.strip().tolist() if c]
        if not active_stf.empty
        else []
    )
    staff_role_map = (
        dict(
            zip(
                active_stf["종사자코드"].astype(str).str.strip(),
                active_stf["직종"].astype(str).str.strip(),
            )
        )
        if not active_stf.empty
        else {}
    )

    def format_staff(code: str) -> str:
        role = staff_role_map.get(code, "")
        return f"{code} ({role})" if role else code

    log_map = _get_log_select_map(profile)
    st.markdown('<div class="section-heading">🗂️ 작성할 평가일지 종류를 선택하세요</div>', unsafe_allow_html=True)
    selected_label = st.radio(
        "일지 선택",
        options=list(log_map.keys()),
        horizontal=True,
        label_visibility="collapsed",
        key=f"smart_log_selector_{profile['code']}",
    )
    selected_sheet = log_map[selected_label]

    if selected_sheet == SHEET_CARE_LOG:
        _render_form_care(active_res, resident_codes, staff_codes, format_staff, facility_name, profile, current_user)
    elif selected_sheet == SHEET_PROGRAM_LOG:
        _render_form_program(resident_codes, staff_codes, format_staff, facility_name, profile, current_user)
    elif selected_sheet == SHEET_SAFETY_LOG:
        _render_form_safety(staff_codes, format_staff, facility_name, profile, current_user)
    elif selected_sheet == SHEET_MEETING_LOG:
        _render_form_meeting(staff_codes, format_staff, facility_name, profile, current_user)


def _render_vision_analysis_bar(
    attached_photos: list[Any],
    prefix: str,
    log_type: str,
    profile: dict[str, Any],
    raw_pending_key: str | None,
    official_pending_key: str,
) -> None:
    """첨부된 현장 사진을 Gemini Vision으로 판독해 입력창에 자동 채우는 바."""
    if not attached_photos:
        return
    vc1, vc2 = st.columns([1.1, 1.4])
    with vc1:
        purpose = st.selectbox(
            "🔍 AI 사진 판독 용도",
            options=VISION_PURPOSES,
            key=f"{prefix}_vision_purpose",
        )
    with vc2:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        if st.button(
            "✨ AI 사진 자동 판독 → 기록 채우기",
            key=f"{prefix}_btn_vision",
            use_container_width=True,
        ):
            photo = attached_photos[0]
            with st.spinner("Gemini Vision이 사진을 판독해 기록을 작성하는 중입니다..."):
                raw_out, off_out, eng = analyze_field_photo(
                    image_bytes=photo.getvalue(),
                    mime_type=getattr(photo, "type", None) or "image/jpeg",
                    purpose=purpose,
                    log_type=log_type,
                    facility_profile=profile,
                )
            if raw_pending_key:
                st.session_state[raw_pending_key] = raw_out
            st.session_state[official_pending_key] = off_out
            st.session_state[f"{prefix}_ai_engine"] = eng
            st.rerun()


def _render_form_care(
    active_res: pd.DataFrame,
    resident_codes: list[str],
    staff_codes: list[str],
    format_staff: Any,
    facility_name: str,
    profile: dict[str, Any],
    current_user: str = "",
) -> None:
    """① 일일 상태 및 급여제공 기록 (기관 유형별 전용 입력 블록 자동 전환)."""
    if st.session_state.pop("reset_care_form", False):
        st.session_state["care_raw_note"] = ""
        st.session_state["care_official_note"] = ""
        st.session_state["care_need_nursing"] = False
        st.session_state["care_need_guardian"] = False
        st.session_state["care_vf_open"] = False
        st.session_state.pop("care_ai_engine", None)

    pending_raw = st.session_state.pop("pending_care_raw", None)
    if pending_raw is not None:
        st.session_state["care_raw_note"] = pending_raw
    pending_ai = st.session_state.pop("pending_care_official", None)
    if pending_ai is not None:
        st.session_state["care_official_note"] = pending_ai

    if not resident_codes or not staff_codes:
        st.warning("`MASTER_수급자`(입소중/이용중) 또는 `MASTER_종사자`(재직) 데이터가 없습니다.")
        return

    mode = profile["mode"]
    st.markdown(
        f'<span class="mode-pill">✨ {html.escape(profile["short_name"])} ({html.escape(profile["benefit_type"])}) 전용 입력 모드 활성화</span>',
        unsafe_allow_html=True,
    )

    st.markdown(f'<div class="section-heading">1. {html.escape(profile["recipient_label"])} 및 작성자 선택</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        resident_code = st.selectbox(
            f"👴 어르신 선택 ({profile['status_label']})",
            resident_codes,
            key="care_res",
        )
    with c2:
        default_stf_idx = staff_codes.index(current_user) if current_user in staff_codes else 0
        staff_code = st.selectbox(
            "👩‍⚕️ 작성자 선택 (재직)",
            staff_codes,
            index=default_stf_idx,
            format_func=format_staff,
            key="care_stf",
        )

    # 주의사항_요약 경고 배너
    res_row = active_res[active_res["수급자코드"].astype(str).str.strip() == resident_code].iloc[0]
    caution = str(res_row.get("주의사항_요약", "")).strip() or "등록된 특이 주의사항이 없습니다."
    grade = str(res_row.get("등급", "")).strip()
    start_dt = str(res_row.get("입소일", "")).strip()
    cycle = str(res_row.get("보호자_연락주기", "")).strip()
    meta_parts = [
        p
        for p in [
            f"등급: {grade}" if grade else "",
            f"{profile['start_date_label']}: {start_dt}" if start_dt else "",
            f"보호자 연락주기: {cycle}" if cycle else "",
        ]
        if p
    ]
    meta_html = f'<div class="caution-sub">{"  |  ".join(html.escape(p) for p in meta_parts)}</div>' if meta_parts else ""

    st.markdown(
        f"""
        <div class="caution-banner">
            <div class="caution-title">🚨 [{html.escape(resident_code)}] 어르신 주의사항</div>
            <div class="caution-body">{html.escape(caution).replace(chr(10), '<br>')}</div>
            {meta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 기관 유형별 전용 입력 블록
    extra_fields: dict[str, str] = {"기관유형": profile["short_name"]}
    ai_context: dict[str, Any] = {
        "기관명": facility_name,
        "기관유형": profile["short_name"],
        "수급자": resident_code,
    }

    if mode == "residential":
        st.markdown('<div class="section-heading">2. 24시간 생활케어 · 식사 및 배설 상태</div>', unsafe_allow_html=True)
        meal_intake = st.radio("🍚 식사 섭취량", MEAL_OPTIONS, horizontal=True, key="care_meal")
        excretion = st.radio("🚻 배설 상태", EXCRETION_OPTIONS, horizontal=True, key="care_excr")
        life_care = st.multiselect(
            "🛏️ 24시간 생활케어 실시 항목 (체위변경 · 낙상예방 등)",
            options=RESIDENTIAL_CARE_CHECKS,
            default=["낙상예방 침상난간·보행지원"],
            key="care_residential_checks",
        )
        if life_care:
            extra_fields["생활케어_항목"] = ", ".join(life_care)
            ai_context["생활케어"] = ", ".join(life_care)

    elif mode == "day_care":
        st.markdown('<div class="section-heading">2. 송영 확인 · 중식/간식 · 인지·신체활동 반응</div>', unsafe_allow_html=True)
        ride_type = st.radio("🚐 송영 구분", DAYCARE_RIDE_OPTIONS, horizontal=True, key="dc_ride_type")
        tc1, tc2 = st.columns(2)
        with tc1:
            arrival_t = st.time_input("🕘 등원 시간", value=time(9, 0), key="dc_arrival")
        with tc2:
            depart_t = st.time_input("🕔 하원 시간", value=time(17, 0), key="dc_depart")
        ride_safe = st.checkbox("🛡️ 차량 승·하차 안전 및 안전벨트 착용 확인 완료", value=True, key="dc_ride_safe")

        meal_intake = st.radio("🍱 중식·간식 섭취량", MEAL_OPTIONS, horizontal=True, key="care_meal")
        excretion = st.radio("🚻 배설·화장실 지원 상태", EXCRETION_OPTIONS, horizontal=True, key="care_excr")
        activity_react = st.radio(
            "🧩 인지·신체활동 참여 반응",
            DAYCARE_REACTION_OPTIONS,
            horizontal=True,
            key="dc_activity_react",
        )
        ride_summary = f"{ride_type} (등원 {arrival_t.strftime('%H:%M')} ~ 하원 {depart_t.strftime('%H:%M')}, 차량안전확인 {'완료' if ride_safe else '미확인'})"
        extra_fields["송영_확인"] = ride_summary
        extra_fields["활동_참여반응"] = activity_react
        ai_context["송영_확인"] = ride_summary
        ai_context["송영_안전확인"] = ride_safe
        ai_context["활동_참여반응"] = activity_react

    else:  # home_visit
        st.markdown('<div class="section-heading">2. 방문 급여종류 · 서비스 제공시간 · 주요 지원영역</div>', unsafe_allow_html=True)
        visit_type = st.radio("🏠 급여종류 선택", VISIT_BENEFIT_OPTIONS, horizontal=True, key="hv_type")
        vc1, vc2 = st.columns(2)
        with vc1:
            start_t = st.time_input("🕘 서비스 시작 시간", value=time(9, 30), key="hv_start")
        with vc2:
            end_t = st.time_input("🕛 서비스 종료 시간", value=time(12, 30), key="hv_end")
        duration_min = (end_t.hour * 60 + end_t.minute) - (start_t.hour * 60 + start_t.minute)
        if duration_min > 0:
            st.caption(f"⏱️ 총 서비스 제공시간: **{duration_min}분 ({duration_min // 60}시간 {duration_min % 60}분)**")
        support_areas = st.multiselect(
            "🤝 주요 지원영역 선택 (복수 선택 가능)",
            options=VISIT_SUPPORT_AREAS,
            default=["신체활동지원", "일상생활지원"],
            key="hv_support_areas",
        )
        meal_intake = st.radio("🍚 식사 섭취 관찰", MEAL_OPTIONS, horizontal=True, key="care_meal")
        excretion = st.radio("🚻 배설 상태 관찰", EXCRETION_OPTIONS, horizontal=True, key="care_excr")

        time_str = f"{start_t.strftime('%H:%M')}~{end_t.strftime('%H:%M')}" + (f"({duration_min}분)" if duration_min > 0 else "")
        extra_fields["방문_급여종류"] = visit_type
        extra_fields["서비스_제공시간"] = time_str
        if support_areas:
            extra_fields["주요_지원영역"] = ", ".join(support_areas)
        ai_context["방문_급여종류"] = visit_type
        ai_context["서비스_제공시간"] = time_str
        ai_context["주요_지원영역"] = ", ".join(support_areas)

    chk1, chk2 = st.columns(2)
    with chk1:
        need_nursing = st.checkbox("🩺 간호인계 필요", key="care_need_nursing")
    with chk2:
        need_guardian = st.checkbox("📞 보호자안내 필요", key="care_need_guardian")

    ai_context["식사_섭취량"] = meal_intake
    ai_context["배설_상태"] = excretion
    ai_context["간호인계_필요"] = need_nursing
    ai_context["보호자안내_필요"] = need_guardian

    st.markdown('<div class="section-heading">3. 특이사항 실시간 음성 입력 & AI 공식 문체 변환</div>', unsafe_allow_html=True)
    render_voice_input_widget("현장 원문 입력", "care_voice")

    raw_note = st.text_area(
        "🎙️ 현장 원문 입력 (음성 자동 반영 또는 직접 입력)",
        height=120,
        placeholder="위 [🎙️ 음성 입력 시작] 버튼을 눌러 말씀하시거나 직접 입력해 주세요.",
        key="care_raw_note",
    )

    if st.button("✨ AI 공단평가 공식 문체 변환", key="btn_ai_care", use_container_width=True):
        if not raw_note.strip():
            st.warning("먼저 특이사항 원문을 입력해 주세요.")
        else:
            with st.spinner(f"{profile['short_name']}({profile['benefit_type']}) 공단 평가 공식 문체로 변환 중..."):
                converted, engine = convert_to_official_style(
                    raw_note,
                    log_type=profile["care_tab_title"],
                    context=ai_context,
                    facility_profile=profile,
                )
            st.session_state["pending_care_official"] = converted
            st.session_state["care_ai_engine"] = engine
            st.rerun()

    if st.session_state.get("care_ai_engine"):
        st.caption(f"✨ 변환 엔진: **{st.session_state['care_ai_engine']}** (필요 시 아래 내용을 수정한 뒤 저장할 수 있습니다)")

    official_note = st.text_area(
        "📄 공단 평가용 공식 문체 (미리보기 / 수정 가능 — 비워두면 원문 그대로 저장)",
        height=110,
        key="care_official_note",
    )
    render_clipboard_copy_button(
        official_note.strip() or raw_note.strip(),
        "📋 기존 전산(케어포·이지케어·롱텀) 붙여넣기용 복사",
        accent="indigo",
    )

    attached_photos = render_camera_and_gallery_widget("care")
    _render_vision_analysis_bar(
        attached_photos,
        prefix="care",
        log_type=profile["care_tab_title"],
        profile=profile,
        raw_pending_key="pending_care_raw",
        official_pending_key="pending_care_official",
    )

    base_eval = profile["default_eval_care"]
    eval_code = f"{base_eval}, {profile['default_eval_rights']}" if need_guardian else base_eval
    st.caption(f"ℹ️ 자동 저장 정보: 평가영역코드 `{eval_code}` · 결재상태 `대기` · 한국시간(KST)")

    if st.button(f"💾 {profile['care_tab_title']} 저장하기", type="primary", use_container_width=True):
        try:
            with st.spinner("구글 시트에 저장하는 중입니다..."):
                now = get_kst_now()
                record_id = generate_record_id(SHEET_CARE_LOG)
                created_at = now.strftime("%Y-%m-%d %H:%M:%S")
                saved_photos = _save_attached_photos(attached_photos, record_id)

                final_official = official_note.strip() or raw_note.strip()
                record = {
                    "기록ID": record_id,
                    "작성일시": created_at,
                    "수급자코드": resident_code,
                    "작성자코드": staff_code,
                    "식사_섭취량": meal_intake,
                    "배설_상태": excretion,
                    "특이사항_음성원문": raw_note.strip(),
                    "특이사항_공식문체": final_official,
                    "간호인계_필요": need_nursing,
                    "보호자안내_필요": need_guardian,
                    "평가영역코드": eval_code,
                    "결재상태": "대기",
                    "수정사유": "",
                }
                append_log_record(SHEET_CARE_LOG, record, extra_fields=extra_fields)

            st.session_state["last_saved_info"] = {
                "log_label": profile["care_tab_title"],
                "record_id": record_id,
                "date_str": created_at,
                "eval_code": eval_code,
                "photo_count": len(saved_photos),
            }
            st.session_state["reset_care_form"] = True
            st.rerun()
        except SheetsConnectionError as exc:
            render_connection_error(exc)
        except Exception as exc:
            st.error(f"저장 중 오류가 발생했습니다: {exc}")


def _render_form_program(
    resident_codes: list[str],
    staff_codes: list[str],
    format_staff: Any,
    facility_name: str,
    profile: dict[str, Any],
    current_user: str = "",
) -> None:
    """② 프로그램 운영일지 입력 폼."""
    if st.session_state.pop("reset_prg_form", False):
        st.session_state["prg_name"] = ""
        st.session_state["prg_content"] = ""
        st.session_state["prg_vf_open"] = False
        st.session_state.pop("prg_ai_engine", None)

    pending_ai = st.session_state.pop("pending_prg_content", None)
    if pending_ai is not None:
        st.session_state["prg_content"] = pending_ai

    st.markdown('<div class="section-heading">1. 프로그램 기본 정보</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        prg_date = st.date_input("📅 진행일자", value=get_kst_now().date(), key="prg_date")
        prg_name = st.text_input(
            "🎨 프로그램명",
            placeholder="예) 치매예방 색칠놀이, 실버 체조, 인지활동형 방문 프로그램",
            key="prg_name",
        )
    with c2:
        prg_domain = st.selectbox("🏷️ 영역구분", PROGRAM_DOMAIN_OPTIONS, key="prg_domain")
        default_stf_idx = staff_codes.index(current_user) if current_user in staff_codes else 0
        staff_code = (
            st.selectbox("👩‍⚕️ 진행자 선택", staff_codes, index=default_stf_idx, format_func=format_staff, key="prg_stf")
            if staff_codes
            else st.text_input("👩‍⚕️ 진행자코드", key="prg_stf_txt")
        )

    participants = st.multiselect(
        f"👴 참여 수급자 선택 ({profile['status_label']} 어르신)",
        options=resident_codes,
        default=resident_codes,
        key="prg_participants",
    )

    st.markdown('<div class="section-heading">2. 진행내용 및 어르신 반응 (실시간 음성 입력 지원)</div>', unsafe_allow_html=True)
    render_voice_input_widget("진행내용 및 반응", "prg_voice")
    prg_content = st.text_area(
        "📝 진행내용 및 반응",
        height=140,
        placeholder="위 [🎙️ 음성 입력 시작] 버튼을 눌러 말씀하시거나 직접 입력해 주세요.",
        key="prg_content",
    )

    if st.button("✨ AI 공단평가 공식 문체 변환", key="btn_ai_prg", use_container_width=True):
        if not prg_content.strip():
            st.warning("먼저 진행내용 및 반응을 입력해 주세요.")
        else:
            with st.spinner("공단 평가용 프로그램 일지 문체로 변환 중입니다..."):
                converted, engine = convert_to_official_style(
                    prg_content,
                    log_type="프로그램 운영일지",
                    context={"기관명": facility_name, "프로그램명": prg_name, "영역구분": prg_domain},
                    facility_profile=profile,
                )
            st.session_state["pending_prg_content"] = converted
            st.session_state["prg_ai_engine"] = engine
            st.rerun()

    if st.session_state.get("prg_ai_engine"):
        st.caption(f"✨ 변환 엔진: **{st.session_state['prg_ai_engine']}**")
    render_clipboard_copy_button(
        prg_content.strip(),
        "📋 기존 전산(케어포·이지케어·롱텀) 붙여넣기용 복사",
        accent="indigo",
    )

    attached_photos = render_camera_and_gallery_widget("prg")
    _render_vision_analysis_bar(
        attached_photos,
        prefix="prg",
        log_type="프로그램 운영일지",
        profile=profile,
        raw_pending_key=None,
        official_pending_key="pending_prg_content",
    )

    eval_code = st.text_input(
        "🏷️ 평가영역코드",
        value=profile["default_eval_program"],
        key=f"prg_eval_{profile['code']}",
    )

    if st.button("💾 프로그램 운영일지 저장하기", type="primary", use_container_width=True):
        if not prg_name.strip():
            st.warning("프로그램명을 입력해 주세요.")
            return
        try:
            with st.spinner("구글 시트에 저장하는 중입니다..."):
                record_id = generate_record_id(SHEET_PROGRAM_LOG)
                date_str = prg_date.strftime("%Y-%m-%d")
                saved_photos = _save_attached_photos(attached_photos, record_id)
                record = {
                    "기록ID": record_id,
                    "진행일자": date_str,
                    "프로그램명": prg_name.strip(),
                    "영역구분": prg_domain,
                    "진행자코드": staff_code,
                    "참여_수급자목록": ", ".join(participants),
                    "진행내용_및_반응": prg_content.strip(),
                    "증빙사진_URL": ", ".join(saved_photos),
                    "평가영역코드": eval_code.strip() or profile["default_eval_program"],
                    "결재상태": "대기",
                }
                append_log_record(SHEET_PROGRAM_LOG, record)

            st.session_state["last_saved_info"] = {
                "log_label": "프로그램 운영일지",
                "record_id": record_id,
                "date_str": date_str,
                "eval_code": record["평가영역코드"],
                "photo_count": len(saved_photos),
            }
            st.session_state["reset_prg_form"] = True
            st.rerun()
        except SheetsConnectionError as exc:
            render_connection_error(exc)
        except Exception as exc:
            st.error(f"저장 중 오류가 발생했습니다: {exc}")


def _render_form_safety(
    staff_codes: list[str],
    format_staff: Any,
    facility_name: str,
    profile: dict[str, Any],
    current_user: str = "",
) -> None:
    """③ 환경안전·소독 일지 입력 폼."""
    if st.session_state.pop("reset_safe_form", False):
        st.session_state["safe_result"] = ""
        st.session_state["safe_action"] = ""
        st.session_state["safe_vf_open"] = False
        st.session_state.pop("safe_ai_engine", None)

    pending_ai = st.session_state.pop("pending_safe_result", None)
    if pending_ai is not None:
        st.session_state["safe_result"] = pending_ai

    st.markdown('<div class="section-heading">1. 환경안전·소독 점검 정보</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        safe_date = st.date_input("📅 점검일자", value=get_kst_now().date(), key="safe_date")
        safe_type = st.selectbox("🛡️ 점검유형", SAFETY_TYPE_OPTIONS, key="safe_type")
    with c2:
        default_stf_idx = staff_codes.index(current_user) if current_user in staff_codes else 0
        staff_code = (
            st.selectbox("👷 점검자 선택", staff_codes, index=default_stf_idx, format_func=format_staff, key="safe_stf")
            if staff_codes
            else st.text_input("👷 점검자코드", key="safe_stf_txt")
        )
        safe_status = st.radio("🚦 이상유무", SAFETY_STATUS_OPTIONS, horizontal=True, key="safe_status")

    st.markdown('<div class="section-heading">2. 점검항목 결과 및 조치내용 (실시간 음성 입력 지원)</div>', unsafe_allow_html=True)
    render_voice_input_widget("점검항목 및 결과", "safe_voice")
    safe_result = st.text_area(
        "📋 점검항목 및 결과",
        height=120,
        placeholder="위 [🎙️ 음성 입력 시작] 버튼을 눌러 말씀하시거나 직접 입력해 주세요.",
        key="safe_result",
    )

    if st.button("✨ AI 공단평가 공식 문체 변환", key="btn_ai_safe", use_container_width=True):
        if not safe_result.strip():
            st.warning("먼저 점검항목 및 결과를 입력해 주세요.")
        else:
            with st.spinner("공단 평가용 환경안전 일지 문체로 변환 중입니다..."):
                converted, engine = convert_to_official_style(
                    safe_result,
                    log_type="환경안전·소독 일지",
                    context={"기관명": facility_name, "점검유형": safe_type, "이상유무": safe_status},
                    facility_profile=profile,
                )
            st.session_state["pending_safe_result"] = converted
            st.session_state["safe_ai_engine"] = engine
            st.rerun()

    if st.session_state.get("safe_ai_engine"):
        st.caption(f"✨ 변환 엔진: **{st.session_state['safe_ai_engine']}**")
    render_clipboard_copy_button(
        safe_result.strip(),
        "📋 기존 전산(케어포·이지케어·롱텀) 붙여넣기용 복사",
        accent="indigo",
    )

    safe_action = st.text_area(
        "🔧 조치내용 (이상 발생 시 또는 예방 조치 사항)",
        height=90,
        placeholder="이상 없을 경우 비워두시거나 '특이사항 없음'으로 기록하세요.",
        key="safe_action",
    )

    attached_photos = render_camera_and_gallery_widget("safe")
    _render_vision_analysis_bar(
        attached_photos,
        prefix="safe",
        log_type="환경안전·소독 일지",
        profile=profile,
        raw_pending_key=None,
        official_pending_key="pending_safe_result",
    )

    eval_code = st.text_input(
        "🏷️ 평가영역코드",
        value=profile["default_eval_safety"],
        key=f"safe_eval_{profile['code']}",
    )

    if st.button("💾 환경안전·소독 일지 저장하기", type="primary", use_container_width=True):
        if not safe_result.strip():
            st.warning("점검항목 및 결과를 입력해 주세요.")
            return
        try:
            with st.spinner("구글 시트에 저장하는 중입니다..."):
                record_id = generate_record_id(SHEET_SAFETY_LOG)
                date_str = safe_date.strftime("%Y-%m-%d")
                saved_photos = _save_attached_photos(attached_photos, record_id)
                record = {
                    "기록ID": record_id,
                    "점검일자": date_str,
                    "점검유형": safe_type,
                    "점검자코드": staff_code,
                    "점검항목_결과": safe_result.strip(),
                    "이상유무": safe_status,
                    "조치내용": safe_action.strip(),
                    "증빙사진_URL": ", ".join(saved_photos),
                    "평가영역코드": eval_code.strip() or profile["default_eval_safety"],
                    "결재상태": "대기",
                }
                append_log_record(SHEET_SAFETY_LOG, record)

            st.session_state["last_saved_info"] = {
                "log_label": "환경안전·소독 일지",
                "record_id": record_id,
                "date_str": date_str,
                "eval_code": record["평가영역코드"],
                "photo_count": len(saved_photos),
            }
            st.session_state["reset_safe_form"] = True
            st.rerun()
        except SheetsConnectionError as exc:
            render_connection_error(exc)
        except Exception as exc:
            st.error(f"저장 중 오류가 발생했습니다: {exc}")


def _render_form_meeting(
    staff_codes: list[str],
    format_staff: Any,
    facility_name: str,
    profile: dict[str, Any],
    current_user: str = "",
) -> None:
    """④ 회의 및 교육 일지 입력 폼."""
    if st.session_state.pop("reset_edu_form", False):
        st.session_state["edu_title"] = ""
        st.session_state["edu_content"] = ""
        st.session_state["edu_vf_open"] = False
        st.session_state.pop("edu_ai_engine", None)

    pending_ai = st.session_state.pop("pending_edu_content", None)
    if pending_ai is not None:
        st.session_state["edu_content"] = pending_ai

    st.markdown('<div class="section-heading">1. 회의 및 교육 기본 정보</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        edu_date = st.date_input("📅 실시일자", value=get_kst_now().date(), key="edu_date")
        edu_type = st.selectbox("📌 구분", MEETING_TYPE_OPTIONS, key="edu_type")
    with c2:
        edu_title = st.text_input(
            "📝 제목 / 안건",
            placeholder="예) 2026년 하반기 노인학대예방교육, 월례 사례회의",
            key="edu_title",
        )
        default_host = format_staff(staff_codes[0]) if staff_codes else ""
        edu_host = st.text_input(
            "🎤 강사 / 주관자",
            value=default_host,
            placeholder="예) 이O영 시설장, 외부강사",
            key="edu_host",
        )

    attendees = st.multiselect(
        "👥 참석자 선택 (재직 종사자)",
        options=staff_codes,
        default=staff_codes,
        format_func=format_staff,
        key="edu_attendees",
    )

    st.markdown('<div class="section-heading">2. 주요내용 및 결정사항 (실시간 음성 입력 지원)</div>', unsafe_allow_html=True)
    render_voice_input_widget("주요내용 및 결정사항", "edu_voice")
    edu_content = st.text_area(
        "📋 주요내용 및 결정사항",
        height=140,
        placeholder="위 [🎙️ 음성 입력 시작] 버튼을 눌러 말씀하시거나 직접 입력해 주세요.",
        key="edu_content",
    )

    if st.button("✨ AI 공단평가 공식 문체 변환", key="btn_ai_edu", use_container_width=True):
        if not edu_content.strip():
            st.warning("먼저 주요내용 및 결정사항을 입력해 주세요.")
        else:
            with st.spinner("공단 평가용 회의·교육 일지 문체로 변환 중입니다..."):
                converted, engine = convert_to_official_style(
                    edu_content,
                    log_type="회의 및 교육 일지",
                    context={"기관명": facility_name, "구분": edu_type, "제목": edu_title},
                    facility_profile=profile,
                )
            st.session_state["pending_edu_content"] = converted
            st.session_state["edu_ai_engine"] = engine
            st.rerun()

    if st.session_state.get("edu_ai_engine"):
        st.caption(f"✨ 변환 엔진: **{st.session_state['edu_ai_engine']}**")
    render_clipboard_copy_button(
        edu_content.strip(),
        "📋 기존 전산(케어포·이지케어·롱텀) 붙여넣기용 복사",
        accent="indigo",
    )

    attached_photos = render_camera_and_gallery_widget("edu")
    _render_vision_analysis_bar(
        attached_photos,
        prefix="edu",
        log_type="회의 및 교육 일지",
        profile=profile,
        raw_pending_key=None,
        official_pending_key="pending_edu_content",
    )

    eval_code = st.text_input(
        "🏷️ 평가영역코드",
        value=profile["default_eval_meeting"],
        key=f"edu_eval_{profile['code']}",
    )

    if st.button("💾 회의 및 교육 일지 저장하기", type="primary", use_container_width=True):
        if not edu_title.strip():
            st.warning("제목 또는 안건을 입력해 주세요.")
            return
        try:
            with st.spinner("구글 시트에 저장하는 중입니다..."):
                record_id = generate_record_id(SHEET_MEETING_LOG)
                date_str = edu_date.strftime("%Y-%m-%d")
                saved_photos = _save_attached_photos(attached_photos, record_id)
                record = {
                    "기록ID": record_id,
                    "실시일자": date_str,
                    "구분": edu_type,
                    "제목_안건": edu_title.strip(),
                    "강사_주관자": edu_host.strip(),
                    "참석자_코드목록": ", ".join(attendees),
                    "주요내용_결정사항": edu_content.strip(),
                    "증빙자료_URL": ", ".join(saved_photos),
                    "평가영역코드": eval_code.strip() or profile["default_eval_meeting"],
                    "결재상태": "대기",
                }
                append_log_record(SHEET_MEETING_LOG, record)

            st.session_state["last_saved_info"] = {
                "log_label": "회의 및 교육 일지",
                "record_id": record_id,
                "date_str": date_str,
                "eval_code": record["평가영역코드"],
                "photo_count": len(saved_photos),
            }
            st.session_state["reset_edu_form"] = True
            st.rerun()
        except SheetsConnectionError as exc:
            render_connection_error(exc)
        except Exception as exc:
            st.error(f"저장 중 오류가 발생했습니다: {exc}")


# ==============================================================================
# TAB 3: 기관 유형 맞춤형 공단평가 A4 서식 출력 & 시설장 원클릭 결재
# ==============================================================================
def render_tab_print_and_approve(
    all_logs: dict[str, pd.DataFrame],
    facility_name: str,
    profile: dict[str, Any],
    is_director: bool = False,
    current_user: str = "",
) -> None:
    approved_notice = st.session_state.pop("approved_notice", None)
    if approved_notice:
        st.success(approved_notice)

    if is_director:
        st.caption("👑 **시설장 전체 관리 모드**: 모든 종사자의 기록 조회, 원클릭 최종 결재(승인), 공단 정기평가용 정식 A4 결재 서식 출력이 가능합니다.")
    else:
        user_disp = current_user or "선택된 담당자"
        st.info(
            f"👤 **담당자 권한 모드 ({user_disp})**: 본인이 작성한 기록 조회 및 초안 인쇄가 가능합니다. "
            "전체 기록 관리 및 최종 결재(`승인`)는 왼쪽 사이드바에서 **👑 시설장** 인증 후 이용할 수 있습니다."
        )

    top1, top2 = st.columns([4, 1])
    with top1:
        st.markdown(
            f'<div class="section-heading">🔎 {html.escape(profile["short_name"])} 공단평가 서식 조회 및 결재</div>',
            unsafe_allow_html=True,
        )
    with top2:
        if st.button("🔄 목록 새로고침", key="tab3_refresh", use_container_width=True):
            clear_all_caches()
            st.rerun()

    log_map = _get_log_select_map(profile)
    selected_label = st.radio(
        "조회 일지 선택",
        options=list(log_map.keys()),
        horizontal=True,
        label_visibility="collapsed",
        key=f"print_log_selector_{profile['code']}",
    )
    sheet_name = log_map[selected_label]
    meta = LOG_SHEET_META[sheet_name]
    doc_title = profile["doc_titles"].get(sheet_name, meta["doc_title"])
    df = all_logs.get(sheet_name, pd.DataFrame()).copy()

    if df.empty:
        st.info(f"아직 `{doc_title}`에 저장된 기록이 없습니다. 2번 탭에서 먼저 기록을 작성해 주세요.")
        return

    valid_dates = df["_기준일자"].dropna().tolist() if "_기준일자" in df.columns else []
    today_kst = get_kst_now().date()
    default_start = min(valid_dates) if valid_dates else (today_kst - timedelta(days=7))
    default_end = max(valid_dates) if valid_dates else today_kst

    resident_filter_options = ["전체"]
    if sheet_name == SHEET_CARE_LOG and "수급자코드" in df.columns:
        resident_filter_options += sorted(
            [r for r in df["수급자코드"].astype(str).str.strip().unique() if r]
        )
    elif sheet_name == SHEET_PROGRAM_LOG and "참여_수급자목록" in df.columns:
        tokens: set[str] = set()
        for val in df["참여_수급자목록"].astype(str):
            for tok in val.split(","):
                if tok.strip():
                    tokens.add(tok.strip())
        resident_filter_options += sorted(tokens)

    status_options = ["전체", "대기", "승인", "완료"]

    fc1, fc2, fc3, fc4 = st.columns([1.15, 1.15, 1.15, 1.0])
    with fc1:
        start_date: date = st.date_input("📅 시작일", value=default_start, key=f"flt_s_{sheet_name}")
    with fc2:
        end_date: date = st.date_input("📅 종료일", value=default_end, key=f"flt_e_{sheet_name}")
    with fc3:
        selected_res = st.selectbox(
            "👴 수급자별 필터",
            options=resident_filter_options,
            disabled=(len(resident_filter_options) <= 1),
            key=f"flt_r_{sheet_name}",
        )
    with fc4:
        selected_status = st.selectbox(
            "✅ 결재상태",
            options=status_options,
            key=f"flt_st_{sheet_name}",
        )

    filtered = df.copy()
    if start_date and end_date and "_기준일자" in filtered.columns:
        filtered = filtered[
            filtered["_기준일자"].notna()
            & (filtered["_기준일자"] >= start_date)
            & (filtered["_기준일자"] <= end_date)
        ]

    if selected_res != "전체":
        if sheet_name == SHEET_CARE_LOG and "수급자코드" in filtered.columns:
            filtered = filtered[filtered["수급자코드"].astype(str).str.strip() == selected_res]
        elif sheet_name == SHEET_PROGRAM_LOG and "참여_수급자목록" in filtered.columns:
            filtered = filtered[
                filtered["참여_수급자목록"].astype(str).apply(
                    lambda x: selected_res in [t.strip() for t in x.split(",")]
                )
            ]

    if selected_status != "전체" and "결재상태" in filtered.columns:
        filtered = filtered[filtered["결재상태"].astype(str).str.strip() == selected_status]

    # 담당자 권한일 경우 본인 작성/참여 기록으로 자동 범위 제한
    if not is_director and current_user:
        author_col_map = {
            SHEET_CARE_LOG: "작성자코드",
            SHEET_PROGRAM_LOG: "진행자코드",
            SHEET_SAFETY_LOG: "점검자코드",
            SHEET_MEETING_LOG: "참석자_코드목록",
        }
        author_col = author_col_map.get(sheet_name)
        if author_col and author_col in filtered.columns:
            if author_col == "참석자_코드목록":
                filtered = filtered[
                    filtered[author_col].astype(str).str.contains(current_user, regex=False, na=False)
                    | filtered.get("강사_주관자", pd.Series("", index=filtered.index)).astype(str).str.contains(current_user, regex=False, na=False)
                ]
            else:
                filtered = filtered[filtered[author_col].astype(str).str.strip() == current_user]

    date_col = meta["date_col"]
    if date_col in filtered.columns:
        filtered = filtered.sort_values(by=date_col, ascending=False).reset_index(drop=True)

    photo_col = meta.get("photo_col")
    photo_flags: list[str] = []
    for _, row in filtered.iterrows():
        rid = str(row.get("기록ID", "")).strip()
        p_val = str(row.get(photo_col, "")).strip() if photo_col and photo_col in row else ""
        cnt = len(find_photos_for_record(rid, p_val))
        photo_flags.append(f"📸 {cnt}장" if cnt > 0 else "-")

    visible_cols = [c for c in filtered.columns if not c.startswith("_") and not c.endswith("_bool")]
    display_df = filtered[visible_cols].copy()
    display_df["현장사진"] = photo_flags

    st.dataframe(display_df, use_container_width=True, hide_index=True, height=340)

    # 시설장 원클릭 결재 영역 (권한별 제어)
    pending_df = (
        filtered[filtered["결재상태"].astype(str).str.strip() == "대기"]
        if "결재상태" in filtered.columns
        else pd.DataFrame()
    )
    st.markdown('<div class="section-heading">✍️ 시설장 원클릭 전자결재 (대기 → 승인)</div>', unsafe_allow_html=True)

    if not is_director:
        st.markdown(
            """
            <div class="lock-banner">
                🔒 시설장 전용 결재 권한입니다. 왼쪽 사이드바의 [접속 권한 선택]에서 <strong>👑 시설장</strong> 모드로 인증하면 원클릭 최종 결재(대기 → 승인)가 활성화됩니다.
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.button(
            "🔒 시설장 전용 결재 권한 (잠금됨)",
            disabled=True,
            use_container_width=True,
            key=f"btn_locked_approve_{sheet_name}",
        )
    elif pending_df.empty:
        st.info("✅ 현재 조회된 기록 중 미결재(`대기`) 건이 없습니다.")
    else:
        pending_ids = [str(rid).strip() for rid in pending_df["기록ID"].tolist() if str(rid).strip()]
        id_label_map: dict[str, str] = {}
        for _, row in pending_df.iterrows():
            rid = str(row.get("기록ID", "")).strip()
            d_txt = str(row.get(date_col, "")).strip()
            subj = (
                str(row.get("수급자코드", "")).strip()
                or str(row.get("프로그램명", "")).strip()
                or str(row.get("점검유형", "")).strip()
                or str(row.get("제목_안건", "")).strip()
            )
            id_label_map[rid] = f"{rid} | {d_txt} | {subj}"

        selected_to_approve = st.multiselect(
            f"결재 승인할 기록 선택 (미결재 총 {len(pending_ids)}건)",
            options=pending_ids,
            default=pending_ids,
            format_func=lambda x: id_label_map.get(x, x),
            key=f"approve_select_{sheet_name}",
        )

        ap1, ap2 = st.columns(2)
        with ap1:
            if st.button(
                f"✅ 선택한 {len(selected_to_approve)}건 즉시 승인",
                type="primary",
                disabled=(len(selected_to_approve) == 0),
                use_container_width=True,
                key=f"btn_approve_sel_{sheet_name}",
            ):
                try:
                    with st.spinner("구글 시트 결재상태를 '승인'으로 업데이트하는 중..."):
                        updated_n = approve_log_records(sheet_name, selected_to_approve, "승인")
                    st.session_state["approved_notice"] = (
                        f"✅ 시설장 결재 완료: `{doc_title}` **{updated_n}건**이 `대기` → `승인` 처리되었습니다."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"결재 업데이트 중 오류가 발생했습니다: {exc}")
        with ap2:
            if st.button(
                f"⚡ 조회된 미결재 전체({len(pending_ids)}건) 일괄 승인",
                use_container_width=True,
                key=f"btn_approve_all_{sheet_name}",
            ):
                try:
                    with st.spinner("전체 미결재 건을 승인 처리하는 중..."):
                        updated_n = approve_log_records(sheet_name, pending_ids, "승인")
                    st.session_state["approved_notice"] = (
                        f"✅ 시설장 일괄 결재 완료: `{doc_title}` **{updated_n}건**이 `승인` 처리되었습니다."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"일괄 결재 중 오류가 발생했습니다: {exc}")

    # A4 평가 서식 출력 영역
    st.markdown(
        f'<div class="section-heading">🖨️ 공단 정기평가용 A4 서식 출력 ({html.escape(doc_title)})</div>',
        unsafe_allow_html=True,
    )

    print_df = (
        filtered.sort_values(by=date_col, ascending=True).reset_index(drop=True)
        if date_col in filtered.columns
        else filtered.copy()
    )

    pr1, pr2 = st.columns([2, 1])
    print_btn_label = (
        "🖨️ 공단 정기평가용 정식 A4 결재 서식 인쇄 / PDF 저장"
        if is_director
        else "🖨️ 본인 작성 기록 초안 A4 인쇄 / PDF 저장"
    )
    with pr1:
        trigger_print = st.button(
            print_btn_label,
            type="primary",
            use_container_width=True,
            key=f"btn_print_{sheet_name}",
        )
    with pr2:
        download_html = build_a4_print_html(
            sheet_name=sheet_name,
            df=print_df,
            start_date=start_date,
            end_date=end_date,
            filter_subject=selected_res,
            filter_status=selected_status,
            auto_print=False,
            facility_name=facility_name,
            facility_profile=profile,
        )
        fname = f"{facility_name}_{meta['short']}_공단평가서식_{get_kst_now().strftime('%Y%m%d_%H%M')}.html"
        st.download_button(
            "📥 서식 HTML 파일 저장",
            data=download_html.encode("utf-8"),
            file_name=fname,
            mime="text/html",
            use_container_width=True,
            key=f"btn_dl_{sheet_name}",
        )

    if trigger_print:
        st.session_state["a4_preview_sheet"] = sheet_name
        st.session_state["a4_auto_print"] = True

    if st.session_state.get("a4_preview_sheet") == sheet_name:
        auto_print_now = st.session_state.pop("a4_auto_print", False)
        a4_html = build_a4_print_html(
            sheet_name=sheet_name,
            df=print_df,
            start_date=start_date,
            end_date=end_date,
            filter_subject=selected_res,
            filter_status=selected_status,
            auto_print=auto_print_now,
            facility_name=facility_name,
            facility_profile=profile,
        )
        st.caption(
            "💡 인쇄 창이 자동으로 열리지 않으면 아래 A4 미리보기 우측 상단의 **[🖨️ 인쇄 / PDF 저장]** 버튼을 눌러주세요."
        )
        components.html(a4_html, height=1040, scrolling=True)


# ==============================================================================
# TAB 4: 🤖 AI 스마트평가 비서 (제미나이 특화 3대 초격차 기능)
# ==============================================================================
def _filter_df_by_days(df: pd.DataFrame, days: int | None) -> pd.DataFrame:
    if df.empty or days is None or "_기준일자" not in df.columns:
        return df.copy()
    cutoff = get_kst_now().date() - timedelta(days=days)
    return df[df["_기준일자"].notna() & (df["_기준일자"] >= cutoff)].copy()


def render_tab_ai_assistant(
    residents_df: pd.DataFrame,
    all_logs: dict[str, pd.DataFrame],
    facility_name: str,
    profile: dict[str, Any],
    is_director: bool,
) -> None:
    ai_ok, ai_source = is_gemini_connected()
    if ai_ok:
        st.caption(f"🟢 **Gemini 2.5 Flash AI 초격차 모드 작동 중** ({ai_source})")
    else:
        st.info(
            "🟡 현재 `GEMINI_API_KEY`가 설정되지 않아 **표준 요양 분석·템플릿 모드**로 안전하게 작동합니다. "
            "시설장 모드 로그인 후 왼쪽 사이드바 **[🤖 4. AI 엔진 설정]**에 API 키를 입력하면 Gemini 2.5 Flash 심층 진단이 즉시 활성화됩니다."
        )

    ai_mode = st.radio(
        "AI 기능 선택",
        options=[
            "🛡️ AI 공단 평가·현지조사 사전 감사관",
            "🧠 AI 어르신 상태변화 추이 & 조기경보",
            "💌 AI 보호자 안심 리포트 (카톡·문자)",
        ],
        horizontal=True,
        label_visibility="collapsed",
        key="ai_assistant_submode",
    )

    care_df = all_logs.get(SHEET_CARE_LOG, pd.DataFrame())
    prg_df = all_logs.get(SHEET_PROGRAM_LOG, pd.DataFrame())
    safe_df = all_logs.get(SHEET_SAFETY_LOG, pd.DataFrame())
    edu_df = all_logs.get(SHEET_MEETING_LOG, pd.DataFrame())

    # ------------------------------------------------------------------
    # 1) 🛡️ AI 공단 평가·현지조사 사전 감사관
    # ------------------------------------------------------------------
    if ai_mode.startswith("🛡️"):
        st.markdown('<div class="section-heading">🛡️ AI 공단 평가·현지조사 사전 모의감사관</div>', unsafe_allow_html=True)
        if is_director:
            st.caption("👑 시설장 심층 진단 모드: 공단 평가위원 관점에서 전수 감사 및 A4 진단 보고서 출력이 가능합니다.")
        else:
            st.caption("👤 담당자 열람 모드: 사전 모의감사 결과를 확인하고 기록 품질을 사전에 보완할 수 있습니다.")

        pc1, pc2 = st.columns([1.2, 1.8])
        with pc1:
            period_opt = st.selectbox(
                "📅 감사 대상 기간",
                options=["최근 7일", "최근 30일", "전체 기간"],
                index=1,
                key="audit_period_opt",
            )
        days_map = {"최근 7일": 7, "최근 30일": 30, "전체 기간": None}
        days_val = days_map[period_opt]

        with pc2:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            run_audit_clicked = st.button(
                "🔍 AI 공단 모의감사 실행",
                type="primary",
                use_container_width=True,
                key="btn_run_mock_audit",
            )

        if run_audit_clicked:
            with st.spinner("공단 평가위원 AI가 누적 기록을 전수 감사하는 중입니다..."):
                result = run_mock_audit(
                    residents_df=residents_df,
                    care_df=_filter_df_by_days(care_df, days_val),
                    program_df=_filter_df_by_days(prg_df, days_val),
                    safety_df=_filter_df_by_days(safe_df, days_val),
                    meeting_df=_filter_df_by_days(edu_df, days_val),
                    period_label=period_opt,
                    facility_name=facility_name,
                    facility_profile=profile,
                )
            st.session_state["last_audit_result"] = result

        audit_res = st.session_state.get("last_audit_result")
        if audit_res:
            st.markdown(
                f"""
                <div class="audit-score-hero">
                    <div>
                        <div style="font-size:0.95rem; color:#A5F3FC; font-weight:700;">
                            종합 공단평가 안전 점수 ({html.escape(str(audit_res['period_label']))} · {audit_res['total_checked']}건 점검)
                        </div>
                        <div class="audit-score-num">
                            {audit_res['score']}점 <span style="font-size:1.15rem; color:#FFFFFF;">/ 100 · {html.escape(str(audit_res['grade_label']))}</span>
                        </div>
                    </div>
                    <div style="max-width:560px; font-size:0.98rem; line-height:1.55; color:#F1F5F9;">
                        {html.escape(str(audit_res['summary']))}
                        <div style="margin-top:6px; font-size:0.84rem; color:#CBD5E1;">분석 엔진: {html.escape(str(audit_res['engine']))}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            highs = audit_res.get("high_risks") or []
            meds = audit_res.get("medium_risks") or []
            goods = audit_res.get("good_points") or []

            if highs:
                st.markdown(f"**🔴 즉시 보완 필요 ({len(highs)}건)**")
                for h in highs:
                    st.markdown(
                        f"""
                        <div class="audit-card-red">
                            <div style="font-weight:800; color:#991B1B;">[{html.escape(str(h.get('category', '')))}] {html.escape(str(h.get('target', '')))}</div>
                            <div style="margin-top:4px; color:#1E293B;">{html.escape(str(h.get('detail', '')))}</div>
                            <div style="margin-top:6px; font-size:0.94rem; color:#0F766E; font-weight:700;">💡 수정 권장: {html.escape(str(h.get('suggestion', '')))}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            if meds:
                st.markdown(f"**🟠 주의 점검 ({len(meds)}건)**")
                for m in meds:
                    st.markdown(
                        f"""
                        <div class="audit-card-amber">
                            <div style="font-weight:800; color:#92400E;">[{html.escape(str(m.get('category', '')))}] {html.escape(str(m.get('target', '')))}</div>
                            <div style="margin-top:4px; color:#1E293B;">{html.escape(str(m.get('detail', '')))}</div>
                            <div style="margin-top:6px; font-size:0.94rem; color:#1E3A5F; font-weight:700;">💡 보완 제안: {html.escape(str(m.get('suggestion', '')))}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            if goods:
                st.markdown(f"**🟢 양호 항목 ({len(goods)}건)**")
                for g in goods:
                    st.markdown(
                        f'<div class="audit-card-green">✅ {html.escape(str(g))}</div>',
                        unsafe_allow_html=True,
                    )

            ac1, ac2 = st.columns([2, 1])
            with ac1:
                if st.button("🖨️ A4 모의감사 진단 보고서 인쇄 / PDF 저장", type="primary", use_container_width=True, key="btn_print_audit_a4"):
                    st.session_state["show_audit_a4"] = True
                    st.session_state["audit_a4_autoprint"] = True
            with ac2:
                dl_audit = build_audit_report_a4_html(audit_res, facility_name, profile, auto_print=False)
                st.download_button(
                    "📥 진단 보고서 HTML 저장",
                    data=dl_audit.encode("utf-8"),
                    file_name=f"{facility_name}_AI모의감사보고서_{get_kst_now().strftime('%Y%m%d_%H%M')}.html",
                    mime="text/html",
                    use_container_width=True,
                    key="btn_dl_audit_a4",
                )

            if st.session_state.get("show_audit_a4"):
                auto_p = st.session_state.pop("audit_a4_autoprint", False)
                audit_html = build_audit_report_a4_html(audit_res, facility_name, profile, auto_print=auto_p)
                components.html(audit_html, height=960, scrolling=True)

    # ------------------------------------------------------------------
    # 2) 🧠 AI 어르신 상태변화 추이 & 조기경보
    # ------------------------------------------------------------------
    elif ai_mode.startswith("🧠"):
        st.markdown('<div class="section-heading">🧠 AI 어르신 상태변화 추이 & 조기경보</div>', unsafe_allow_html=True)
        active_res = (
            residents_df[residents_df["상태"].apply(is_active_resident_status)].copy()
            if not residents_df.empty
            else pd.DataFrame()
        )
        res_codes = [c for c in active_res["수급자코드"].astype(str).str.strip().tolist() if c] if not active_res.empty else []
        if not res_codes:
            st.warning("분석할 활성 수급자가 없습니다.")
            return

        tc1, tc2, tc3 = st.columns([1.2, 1.0, 1.2])
        with tc1:
            sel_res = st.selectbox("👴 대상 어르신 선택", res_codes, key="trend_res_sel")
        with tc2:
            trend_period = st.selectbox("📅 분석 기간", ["최근 7일", "최근 14일", "최근 30일", "전체 기간"], index=2, key="trend_period_sel")
        with tc3:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            run_trend = st.button("🧠 AI 상태변화 분석 실행", type="primary", use_container_width=True, key="btn_run_trend")

        t_days_map = {"최근 7일": 7, "최근 14일": 14, "최근 30일": 30, "전체 기간": None}
        res_logs = _filter_df_by_days(care_df, t_days_map[trend_period])
        if not res_logs.empty and "수급자코드" in res_logs.columns:
            res_logs = res_logs[res_logs["수급자코드"].astype(str).str.strip() == sel_res].copy()

        # 식사·배설 분포 미니 차트
        if not res_logs.empty:
            ch1, ch2 = st.columns(2)
            with ch1:
                st.markdown("**🍚 식사 섭취량 분포**")
                meal_counts = res_logs["식사_섭취량"].value_counts()
                st.bar_chart(meal_counts, height=200)
            with ch2:
                st.markdown("**🚻 배설 상태 분포**")
                excr_counts = res_logs["배설_상태"].value_counts()
                st.bar_chart(excr_counts, height=200)

        if run_trend:
            res_row = active_res[active_res["수급자코드"].astype(str).str.strip() == sel_res].iloc[0].to_dict()
            with st.spinner("어르신의 미세한 상태변화와 조기경보 징후를 분석 중입니다..."):
                trend_res = analyze_resident_health_trend(res_row, res_logs, trend_period, profile)
            st.session_state["last_trend_result"] = (sel_res, trend_res)

        saved_trend = st.session_state.get("last_trend_result")
        if saved_trend and saved_trend[0] == sel_res:
            tr = saved_trend[1]
            m = tr["metrics"]
            st.markdown(
                f"""
                <div class="saas-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                        <strong style="font-size:1.15rem; color:#1E3A5F;">{html.escape(sel_res)} 상태변화 AI 종합 진단</strong>
                        <span class="mode-pill" style="margin:0;">{html.escape(str(tr['risk_level']))}</span>
                    </div>
                    <p style="margin-top:0.65rem; font-size:1.02rem; color:#1E293B; line-height:1.6;">{html.escape(str(tr['summary']))}</p>
                    <div style="font-size:0.88rem; color:#64748B;">
                        분석 기록 {m['total']}건 · 식사저하 {m['low_meal']}건 · 배설이상 {m['excr_issue']}건 · 간호인계 {m['nursing_cnt']}건 | 엔진: {html.escape(str(tr['engine']))}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            w_col, a_col = st.columns(2)
            with w_col:
                st.markdown("**🚨 조기경보 징후**")
                for w in tr.get("warnings", []):
                    st.markdown(f'<div class="audit-card-amber">⚠️ {html.escape(str(w))}</div>', unsafe_allow_html=True)
            with a_col:
                st.markdown("**🩺 권장 대응 방안**")
                for a in tr.get("actions", []):
                    st.markdown(f'<div class="audit-card-green">✅ {html.escape(str(a))}</div>', unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # 3) 💌 AI 보호자 안심 리포트 (카톡·문자 발송용)
    # ------------------------------------------------------------------
    else:
        st.markdown('<div class="section-heading">💌 AI 보호자 안심 리포트 (카카오톡·문자 원클릭 생성)</div>', unsafe_allow_html=True)
        active_res = (
            residents_df[residents_df["상태"].apply(is_active_resident_status)].copy()
            if not residents_df.empty
            else pd.DataFrame()
        )
        res_codes = [c for c in active_res["수급자코드"].astype(str).str.strip().tolist() if c] if not active_res.empty else []
        if not res_codes:
            st.warning("리포트를 생성할 활성 수급자가 없습니다.")
            return

        pending_rep = st.session_state.pop("pending_guardian_report", None)
        if pending_rep is not None:
            st.session_state["guardian_report_text"] = pending_rep

        gc1, gc2, gc3 = st.columns([1.1, 1.0, 1.3])
        with gc1:
            g_res = st.selectbox("👴 어르신 선택", res_codes, key="guard_res_sel")
        with gc2:
            g_period = st.selectbox("📅 기간", ["최근 1주", "최근 1개월"], key="guard_period_sel")
        with gc3:
            g_tone = st.selectbox("💬 어조", ["따뜻하고 정중한 존댓말", "간결한 핵심 요약"], key="guard_tone_sel")

        if st.button("✨ 보호자 안부 리포트 생성", type="primary", use_container_width=True, key="btn_gen_guardian"):
            days_n = 7 if g_period == "최근 1주" else 30
            r_care = _filter_df_by_days(care_df, days_n)
            if not r_care.empty and "수급자코드" in r_care.columns:
                r_care = r_care[r_care["수급자코드"].astype(str).str.strip() == g_res]
            r_prg = _filter_df_by_days(prg_df, days_n)
            res_row = active_res[active_res["수급자코드"].astype(str).str.strip() == g_res].iloc[0].to_dict()

            with st.spinner("따뜻한 보호자 안부 메시지를 작성하는 중입니다..."):
                msg, eng = generate_guardian_report(
                    resident_info=res_row,
                    care_logs_df=r_care,
                    program_logs_df=r_prg,
                    period_label=g_period,
                    tone=g_tone,
                    facility_name=facility_name,
                    facility_profile=profile,
                )
            st.session_state["pending_guardian_report"] = msg
            st.session_state["guardian_report_engine"] = eng
            st.rerun()

        if st.session_state.get("guardian_report_engine"):
            st.caption(f"✨ 생성 엔진: **{st.session_state['guardian_report_engine']}** (발송 전 자유롭게 수정하실 수 있습니다)")

        report_msg = st.text_area(
            "💌 생성된 보호자 안부 메시지 (카카오톡 · 문자 발송용)",
            height=240,
            placeholder="위 [✨ 보호자 안부 리포트 생성] 버튼을 누르면 3초 만에 메시지가 작성됩니다.",
            key="guardian_report_text",
        )
        render_clipboard_copy_button(
            report_msg.strip(),
            "📋 카카오톡 · 문자 발송용 메시지 원클릭 복사",
            accent="teal",
        )


# ==============================================================================
# MAIN
# ==============================================================================
def main() -> None:
    inject_premium_css()

    try:
        with st.spinner("구글 시트 6개 탭 데이터를 불러오는 중입니다..."):
            residents_df = load_residents()
            staff_df = load_staff()
            all_logs = {
                SHEET_CARE_LOG: load_log_sheet(SHEET_CARE_LOG),
                SHEET_PROGRAM_LOG: load_log_sheet(SHEET_PROGRAM_LOG),
                SHEET_SAFETY_LOG: load_log_sheet(SHEET_SAFETY_LOG),
                SHEET_MEETING_LOG: load_log_sheet(SHEET_MEETING_LOG),
            }
    except SheetsConnectionError as exc:
        render_luxury_header(st.session_state.get("facility_name", DEFAULT_FACILITY_NAME))
        render_connection_error(exc)
        return

    facility_name, profile, is_director, current_user = render_sidebar_control_center(staff_df)
    render_luxury_header(facility_name)

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "📊 통합 현황 & 법정 기한 경보",
            "📝 현장 스마트 기록 (4대 평가일지)",
            "🖨️ 공단평가 A4 서식 출력 & 시설장 결재",
            "🤖 AI 스마트평가 비서",
        ]
    )

    with tab1:
        render_tab_dashboard(residents_df, staff_df, all_logs, profile)

    with tab2:
        render_tab_smart_input(residents_df, staff_df, facility_name, profile, current_user)

    with tab3:
        render_tab_print_and_approve(all_logs, facility_name, profile, is_director, current_user)

    with tab4:
        render_tab_ai_assistant(residents_df, all_logs, facility_name, profile, is_director)


if __name__ == "__main__":
    main()
