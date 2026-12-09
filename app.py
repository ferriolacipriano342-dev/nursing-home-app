"""노인요양공동생활가정 통합 전자문서 & 공단 정기평가 관리 시스템 (Premium SaaS UI)."""

from __future__ import annotations

import html
from datetime import date, timedelta
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from ai_converter import convert_to_official_style
from print_template import build_a4_print_html
from sheets_client import (
    LOG_SHEET_META,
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
    page_title="요양원 통합 전자문서 & 공단평가 시스템",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="collapsed",
)

MEAL_OPTIONS = ["전량", "1/2이상", "1/2미만", "거부"]
EXCRETION_OPTIONS = ["정상", "변비", "설사", "기저귀교체"]
PROGRAM_DOMAIN_OPTIONS = ["인지기능", "신체기능", "여가활동", "정서지원", "사회적응", "기타"]
SAFETY_TYPE_OPTIONS = ["소방안전", "방역소독", "시설안전", "급식위생", "감염예방", "기타"]
SAFETY_STATUS_OPTIONS = ["양호", "조치필요", "긴급보수"]
MEETING_TYPE_OPTIONS = ["법정의무교육", "직원회의", "사례회의", "직무교육", "보호자간담회", "기타"]

LOG_SELECT_MAP: dict[str, str] = {
    "🩺 ① 일일상태 및 케어": SHEET_CARE_LOG,
    "🎨 ② 프로그램 일지": SHEET_PROGRAM_LOG,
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
            padding-top: 1.1rem !important;
            padding-bottom: 3.5rem !important;
        }

        /* 프리미엄 상단 헤더 */
        .saas-header {
            background: linear-gradient(135deg, #1E3A5F 0%, #164E63 55%, #0F766E 100%);
            color: #FFFFFF;
            padding: 1.45rem 1.75rem;
            border-radius: 18px;
            margin-bottom: 1.15rem;
            box-shadow: 0 10px 26px rgba(30, 58, 95, 0.18);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }
        .saas-header h1 {
            margin: 0;
            font-size: 1.68rem !important;
            font-weight: 800 !important;
            color: #FFFFFF !important;
            letter-spacing: -0.02em;
        }
        .saas-header p {
            margin: 0.35rem 0 0 0;
            font-size: 1.02rem;
            color: #D1FAE5;
            font-weight: 500;
        }
        .saas-header-badge {
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.28);
            backdrop-filter: blur(6px);
            padding: 0.55rem 1rem;
            border-radius: 999px;
            font-size: 0.96rem;
            font-weight: 700;
            color: #FFFFFF;
            white-space: nowrap;
        }

        /* 상단 3개 메인 탭 */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
            background: #E2E8F0;
            padding: 6px;
            border-radius: 15px;
            margin-bottom: 1.35rem;
        }
        .stTabs [data-baseweb="tab"] {
            flex: 1;
            justify-content: center;
            min-height: 56px;
            border-radius: 11px;
            font-size: 1.08rem !important;
            font-weight: 800 !important;
            color: #334155 !important;
            background: transparent;
            padding: 10px 12px !important;
        }
        .stTabs [aria-selected="true"] {
            background: #FFFFFF !important;
            color: #1E3A5F !important;
            box-shadow: 0 3px 10px rgba(15, 23, 42, 0.10);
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
            font-size: 0.98rem;
            font-weight: 700;
            color: #475569;
            margin-bottom: 0.35rem;
        }
        .kpi-value {
            font-size: 2.05rem;
            font-weight: 900;
            color: #0F172A;
            line-height: 1.15;
        }
        .kpi-sub {
            margin-top: 0.35rem;
            font-size: 0.88rem;
            color: #64748B;
            font-weight: 600;
        }

        /* 화이트 카드 컨테이너 */
        .saas-card {
            background: #FFFFFF;
            border-radius: 16px;
            padding: 1.25rem 1.4rem;
            border: 1px solid #E2E8F0;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
            margin-bottom: 1.1rem;
        }
        .section-heading {
            font-size: 1.2rem;
            font-weight: 800;
            color: #1E3A5F;
            margin: 0.7rem 0 0.7rem 0;
            padding-left: 12px;
            border-left: 5px solid #0F766E;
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
            font-size: 1.05rem;
            font-weight: 700;
            color: #0F172A;
        }
        .alarm-meta {
            font-size: 0.94rem;
            color: #475569;
            font-weight: 600;
        }
        .badge-overdue {
            background: #DC2626;
            color: #FFFFFF;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 0.9rem;
            font-weight: 800;
        }
        .badge-soon {
            background: #D97706;
            color: #FFFFFF;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 0.9rem;
            font-weight: 800;
        }

        /* 어르신 주의사항 경고 배너 */
        .caution-banner {
            background: #FFFBEB;
            border: 2px solid #F59E0B;
            border-left: 10px solid #DC2626;
            border-radius: 14px;
            padding: 1rem 1.25rem;
            margin: 0.6rem 0 1.1rem 0;
            box-shadow: 0 4px 12px rgba(217, 119, 6, 0.12);
        }
        .caution-title {
            font-size: 1.12rem;
            font-weight: 800;
            color: #991B1B;
            margin-bottom: 0.3rem;
        }
        .caution-body {
            font-size: 1.16rem;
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

        /* 음성 받아쓰기 안내 배지 */
        .voice-guide-badge {
            background: linear-gradient(90deg, #EFF6FF 0%, #F0FDFA 100%);
            border: 1.5px solid #99F6E4;
            border-radius: 12px;
            padding: 0.7rem 1rem;
            margin: 0.5rem 0 0.65rem 0;
            color: #1E3A5F;
            font-size: 1.02rem;
            font-weight: 700;
            display: flex;
            align-items: center;
            gap: 8px;
        }

        /* 입력 라벨 & 위젯 크게 (50~60대 친화) */
        label, .stSelectbox label, .stMultiSelect label, .stRadio > label,
        .stTextArea label, .stTextInput label, .stDateInput label {
            font-size: 1.08rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
            margin-bottom: 0.3rem !important;
        }

        div[data-baseweb="select"] > div,
        input[type="text"], input[type="date"] {
            min-height: 50px !important;
            font-size: 1.08rem !important;
            border-radius: 12px !important;
            border: 1.5px solid #CBD5E1 !important;
            background-color: #FFFFFF !important;
        }

        textarea {
            font-size: 1.1rem !important;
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
            padding: 12px 18px !important;
            min-height: 52px !important;
            min-width: 112px !important;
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
            font-size: 1.08rem !important;
            font-weight: 800 !important;
            color: #0F172A !important;
        }

        /* 체크박스 크게 */
        .stCheckbox {
            background: #FFFFFF;
            border: 1.5px solid #CBD5E1;
            border-radius: 12px;
            padding: 12px 16px;
        }
        .stCheckbox label p {
            font-size: 1.08rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
        }

        /* 액션 버튼 */
        .stButton > button {
            min-height: 54px !important;
            font-size: 1.12rem !important;
            font-weight: 800 !important;
            border-radius: 13px !important;
            padding: 0.65rem 1.3rem !important;
        }
        .stDownloadButton > button {
            min-height: 54px !important;
            font-size: 1.05rem !important;
            font-weight: 700 !important;
            border-radius: 13px !important;
        }

        /* 모바일 대응 */
        @media (max-width: 768px) {
            .kpi-grid {
                grid-template-columns: repeat(2, 1fr);
            }
            .saas-header h1 {
                font-size: 1.35rem !important;
            }
            .stTabs [data-baseweb="tab"] {
                font-size: 0.95rem !important;
                min-height: 48px;
                padding: 8px 6px !important;
            }
            div[role="radiogroup"] label {
                flex: 1 1 44% !important;
                min-width: 0 !important;
                padding: 11px 8px !important;
            }
        }
        </style>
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

    # 1) 입소중 수급자: 욕구사정_도래일, 급여계획_도래일
    if not residents_df.empty:
        active_res = residents_df[
            residents_df["상태"].astype(str).str.strip() == "입소중"
        ]
        for _, row in active_res.iterrows():
            code = str(row.get("수급자코드", "")).strip()
            grade = str(row.get("등급", "")).strip()
            check_date("수급자", code, grade, "욕구사정 도래일", row.get("욕구사정_도래일"))
            check_date("수급자", code, grade, "급여제공계획 도래일", row.get("급여계획_도래일"))

    # 2) 재직 종사자: 법정교육_만료일, 건강검진_만료일
    if not staff_df.empty:
        active_stf = staff_df[
            staff_df["재직상태"].astype(str).str.strip() == "재직"
        ]
        for _, row in active_stf.iterrows():
            code = str(row.get("종사자코드", "")).strip()
            role = str(row.get("직종", "")).strip()
            check_date("종사자", code, role, "법정의무교육 만료일", row.get("법정교육_만료일"))
            check_date("종사자", code, role, "건강검진 만료일", row.get("건강검진_만료일"))

    alerts.sort(key=lambda x: x["남은일수"])
    return alerts


def _save_attached_photos(
    camera_file: Any,
    gallery_files: list[Any] | None,
    record_id: str,
) -> list[str]:
    """카메라 촬영 + 갤러리 선택 사진을 uploaded_photos/에 저장하고 경로 목록을 반환합니다."""
    files_to_save: list[Any] = []
    if camera_file is not None:
        files_to_save.append(camera_file)
    if gallery_files:
        files_to_save.extend(gallery_files)

    saved_paths: list[str] = []
    for idx, f_obj in enumerate(files_to_save, start=1):
        saved_paths.append(save_uploaded_photo(f_obj, record_id, index=idx))
    return saved_paths


def _render_photo_capture_block(prefix: str) -> tuple[Any, list[Any]]:
    """모든 일지 입력 화면 공통 스마트폰 카메라 촬영 + 갤러리 업로드 UI."""
    st.markdown('<div class="section-heading">📸 현장 증빙 사진 첨부 (선택)</div>', unsafe_allow_html=True)
    p_col1, p_col2 = st.columns(2)
    with p_col1:
        cam_file = st.camera_input(
            "📸 현장 카메라 바로 촬영",
            key=f"{prefix}_camera_photo",
        )
    with p_col2:
        gal_files = st.file_uploader(
            "🖼️ 갤러리 사진 선택 (복수 선택 가능)",
            type=["jpg", "jpeg", "png", "webp"],
            accept_multiple_files=True,
            key=f"{prefix}_gallery_photos",
        )
        if gal_files:
            st.caption(f"✅ 갤러리 사진 {len(gal_files)}장 선택됨 (저장 시 압축 보관)")
    return cam_file, gal_files or []


# ==============================================================================
# TAB 1: 통합 현황 & 만료 경보 대시보드
# ==============================================================================
def render_tab_dashboard(
    residents_df: pd.DataFrame,
    staff_df: pd.DataFrame,
    all_logs: dict[str, pd.DataFrame],
) -> None:
    today_kst = get_kst_now().date()

    top_c1, top_c2 = st.columns([4, 1])
    with top_c1:
        st.markdown('<div class="section-heading">📊 오늘의 전자문서 및 결재 현황</div>', unsafe_allow_html=True)
    with top_c2:
        if st.button("🔄 현황 새로고침", key="dash_refresh", use_container_width=True):
            clear_all_caches()
            st.rerun()

    # 4종 일지 오늘 작성 건수 및 미결재(대기) 건수 집계
    today_counts: dict[str, int] = {}
    pending_counts: dict[str, int] = {}
    total_today = 0
    total_pending = 0
    total_records = 0

    for sheet_name, df in all_logs.items():
        total_records += len(df)
        if not df.empty and "_기준일자" in df.columns:
            t_cnt = int((df["_기준일자"] == today_kst).sum())
        else:
            t_cnt = 0
        if not df.empty and "결재상태" in df.columns:
            p_cnt = int((df["결재상태"].astype(str).str.strip() == "대기").sum())
        else:
            p_cnt = 0
        today_counts[sheet_name] = t_cnt
        pending_counts[sheet_name] = p_cnt
        total_today += t_cnt
        total_pending += p_cnt

    # 만료 경보 계산
    alerts = _collect_expiry_alerts(residents_df, staff_df, today_kst)
    overdue_alerts = [a for a in alerts if a["남은일수"] < 0]
    soon_alerts = [a for a in alerts if 0 <= a["남은일수"] <= 30]

    # 상단 KPI 4카드
    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card teal">
                <div class="kpi-label">📝 오늘 작성된 4종 일지</div>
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

    # 4종 일지별 상세 요약 바
    st.markdown('<div class="section-heading">🗂️ 4종 일지별 오늘 작성 · 미결재 현황</div>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    for col, sheet_name in zip(
        [c1, c2, c3, c4],
        [SHEET_CARE_LOG, SHEET_PROGRAM_LOG, SHEET_SAFETY_LOG, SHEET_MEETING_LOG],
    ):
        meta = LOG_SHEET_META[sheet_name]
        with col:
            st.markdown(
                f"""
                <div class="saas-card" style="padding:1rem 1.1rem; margin-bottom:0.5rem;">
                    <div style="font-size:1.05rem; font-weight:800; color:#1E3A5F;">
                        {meta['icon']} {meta['label']}
                    </div>
                    <div style="margin-top:0.5rem; font-size:0.98rem; color:#334155;">
                        오늘 작성: <strong style="color:#0F766E;">{today_counts[sheet_name]}건</strong> &nbsp;|&nbsp;
                        미결재: <strong style="color:#DC2626;">{pending_counts[sheet_name]}건</strong>
                    </div>
                    <div style="margin-top:0.25rem; font-size:0.86rem; color:#64748B;">
                        누적 총 {len(all_logs[sheet_name])}건
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # 법정 만료일 자동 경보 리스트
    st.markdown(
        '<div class="section-heading">🚨 법정 만료일 · 도래일 자동 경보 (기한 초과 & D-30 임박)</div>',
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

    # 인원 현황 요약
    active_res_cnt = (
        int((residents_df["상태"].astype(str).str.strip() == "입소중").sum())
        if not residents_df.empty
        else 0
    )
    active_stf_cnt = (
        int((staff_df["재직상태"].astype(str).str.strip() == "재직").sum())
        if not staff_df.empty
        else 0
    )
    st.caption(
        f"📌 현재 마스터 기준: 입소중 수급자 **{active_res_cnt}명** · 재직 종사자 **{active_stf_cnt}명** · 기준일 {today_kst.strftime('%Y-%m-%d')} (KST)"
    )


# ==============================================================================
# TAB 2: 현장 스마트 기록 (4종 일지 + 촬영 + AI 공식 문체 변환)
# ==============================================================================
def render_tab_smart_input(
    residents_df: pd.DataFrame,
    staff_df: pd.DataFrame,
) -> None:
    # 저장 완료 배너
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

    # 입소중 수급자 / 재직 종사자 목록 추출
    active_res = (
        residents_df[residents_df["상태"].astype(str).str.strip() == "입소중"].copy()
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

    st.markdown('<div class="section-heading">🗂️ 작성할 일지 종류를 선택하세요</div>', unsafe_allow_html=True)
    selected_label = st.radio(
        "일지 선택",
        options=list(LOG_SELECT_MAP.keys()),
        horizontal=True,
        label_visibility="collapsed",
        key="smart_log_type_selector",
    )
    selected_sheet = LOG_SELECT_MAP[selected_label]

    if selected_sheet == SHEET_CARE_LOG:
        _render_form_care(active_res, resident_codes, staff_codes, format_staff)
    elif selected_sheet == SHEET_PROGRAM_LOG:
        _render_form_program(resident_codes, staff_codes, format_staff)
    elif selected_sheet == SHEET_SAFETY_LOG:
        _render_form_safety(staff_codes, format_staff)
    elif selected_sheet == SHEET_MEETING_LOG:
        _render_form_meeting(staff_codes, format_staff)


def _render_voice_badge() -> None:
    st.markdown(
        """
        <div class="voice-guide-badge">
            📱 스마트폰 키보드의 마이크(🎙️ 음성입력) 버튼을 눌러 편하게 말씀하세요. 아래 AI 버튼이 공단 평가 공식 문체로 다듬어 드립니다.
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_form_care(
    active_res: pd.DataFrame,
    resident_codes: list[str],
    staff_codes: list[str],
    format_staff: Any,
) -> None:
    """① 일일상태 및 케어 입력 폼."""
    if st.session_state.pop("reset_care_form", False):
        st.session_state["care_raw_note"] = ""
        st.session_state["care_official_note"] = ""
        st.session_state["care_need_nursing"] = False
        st.session_state["care_need_guardian"] = False
        st.session_state.pop("care_ai_engine", None)

    pending_ai = st.session_state.pop("pending_care_official", None)
    if pending_ai is not None:
        st.session_state["care_official_note"] = pending_ai

    if not resident_codes or not staff_codes:
        st.warning("`MASTER_수급자`(입소중) 또는 `MASTER_종사자`(재직) 데이터가 없습니다.")
        return

    st.markdown('<div class="section-heading">1. 어르신 및 작성자 선택</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        resident_code = st.selectbox("👴 어르신 선택 (입소중)", resident_codes, key="care_res")
    with c2:
        staff_code = st.selectbox(
            "👩‍⚕️ 작성자 선택 (재직)", staff_codes, format_func=format_staff, key="care_stf"
        )

    # 주의사항_요약 경고 배너
    res_row = active_res[active_res["수급자코드"].astype(str).str.strip() == resident_code].iloc[0]
    caution = str(res_row.get("주의사항_요약", "")).strip() or "등록된 특이 주의사항이 없습니다."
    grade = str(res_row.get("등급", "")).strip()
    cycle = str(res_row.get("보호자_연락주기", "")).strip()
    meta_parts = [p for p in [f"등급: {grade}" if grade else "", f"보호자 연락주기: {cycle}" if cycle else ""] if p]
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

    st.markdown('<div class="section-heading">2. 식사 및 배설 상태</div>', unsafe_allow_html=True)
    meal_intake = st.radio("🍚 식사 섭취량", MEAL_OPTIONS, horizontal=True, key="care_meal")
    excretion = st.radio("🚻 배설 상태", EXCRETION_OPTIONS, horizontal=True, key="care_excr")

    chk1, chk2 = st.columns(2)
    with chk1:
        need_nursing = st.checkbox("🩺 간호인계 필요", key="care_need_nursing")
    with chk2:
        need_guardian = st.checkbox("📞 보호자안내 필요", key="care_need_guardian")

    st.markdown('<div class="section-heading">3. 특이사항 입력 & AI 공식 문체 변환</div>', unsafe_allow_html=True)
    _render_voice_badge()

    raw_note = st.text_area(
        "🎙️ 현장 원문 입력 (음성 받아쓰기 또는 자유 입력)",
        height=120,
        placeholder="예) 점심 밥 잘 드셨고 산책할 때 조금 천천히 걸으심. 기침 두 번 하셨는데 열은 없음.",
        key="care_raw_note",
    )

    if st.button("✨ AI 공단평가 공식 문체 변환", key="btn_ai_care", use_container_width=True):
        if not raw_note.strip():
            st.warning("먼저 특이사항 원문을 입력해 주세요.")
        else:
            with st.spinner("공단 정기평가 공식 문체로 변환하는 중입니다..."):
                converted, engine = convert_to_official_style(
                    raw_note,
                    log_type="일일상태 및 케어",
                    context={
                        "수급자": resident_code,
                        "식사_섭취량": meal_intake,
                        "배설_상태": excretion,
                        "간호인계_필요": need_nursing,
                        "보호자안내_필요": need_guardian,
                    },
                )
            st.session_state["pending_care_official"] = converted
            st.session_state["care_ai_engine"] = engine
            st.rerun()

    engine_used = st.session_state.get("care_ai_engine")
    if engine_used:
        st.caption(f"✨ 변환 엔진: **{engine_used}** (필요 시 아래 내용을 직접 수정한 뒤 저장할 수 있습니다)")

    official_note = st.text_area(
        "📄 공단 평가용 공식 문체 (미리보기 / 수정 가능 — 비워두면 원문 그대로 저장)",
        height=110,
        key="care_official_note",
    )

    cam_file, gal_files = _render_photo_capture_block("care")

    eval_code = "E4_급여제공, E3_수급자권리" if need_guardian else "E4_급여제공"
    st.caption(f"ℹ️ 자동 저장 정보: 평가영역코드 `{eval_code}` · 결재상태 `대기` · 한국시간(KST)")

    if st.button("💾 일일상태 및 케어 기록 저장하기", type="primary", use_container_width=True):
        try:
            with st.spinner("구글 시트에 저장하는 중입니다..."):
                now = get_kst_now()
                record_id = generate_record_id(SHEET_CARE_LOG)
                created_at = now.strftime("%Y-%m-%d %H:%M:%S")
                saved_photos = _save_attached_photos(cam_file, gal_files, record_id)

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
                append_log_record(SHEET_CARE_LOG, record)

            st.session_state["last_saved_info"] = {
                "log_label": "일일상태 및 케어 기록",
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
) -> None:
    """② 프로그램 일지 입력 폼 (LOG_프로그램일지 헤더 자동 매핑)."""
    if st.session_state.pop("reset_prg_form", False):
        st.session_state["prg_name"] = ""
        st.session_state["prg_content"] = ""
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
            placeholder="예) 치매예방 색칠놀이, 실버 체조, 노래교실",
            key="prg_name",
        )
    with c2:
        prg_domain = st.selectbox("🏷️ 영역구분", PROGRAM_DOMAIN_OPTIONS, key="prg_domain")
        staff_code = (
            st.selectbox("👩‍⚕️ 진행자 선택", staff_codes, format_func=format_staff, key="prg_stf")
            if staff_codes
            else st.text_input("👩‍⚕️ 진행자코드", key="prg_stf_txt")
        )

    participants = st.multiselect(
        "👴 참여 수급자 선택 (입소중 어르신)",
        options=resident_codes,
        default=resident_codes,
        key="prg_participants",
    )

    st.markdown('<div class="section-heading">2. 진행내용 및 어르신 반응</div>', unsafe_allow_html=True)
    _render_voice_badge()
    prg_content = st.text_area(
        "📝 진행내용 및 반응",
        height=140,
        placeholder="예) 어르신들이 좋아하는 꽃 그림을 색칠하며 즐겁게 참여하심. 서로 칭찬하며 웃음꽃이 피었음.",
        key="prg_content",
    )

    if st.button("✨ AI 공단평가 공식 문체 변환", key="btn_ai_prg", use_container_width=True):
        if not prg_content.strip():
            st.warning("먼저 진행내용 및 반응을 입력해 주세요.")
        else:
            with st.spinner("공단 평가용 프로그램 일지 문체로 변환 중입니다..."):
                converted, engine = convert_to_official_style(
                    prg_content,
                    log_type="프로그램 일지",
                    context={"프로그램명": prg_name, "영역구분": prg_domain},
                )
            st.session_state["pending_prg_content"] = converted
            st.session_state["prg_ai_engine"] = engine
            st.rerun()

    if st.session_state.get("prg_ai_engine"):
        st.caption(f"✨ 변환 엔진: **{st.session_state['prg_ai_engine']}**")

    cam_file, gal_files = _render_photo_capture_block("prg")

    eval_code = st.text_input("🏷️ 평가영역코드", value="E4_급여제공", key="prg_eval")

    if st.button("💾 프로그램 일지 저장하기", type="primary", use_container_width=True):
        if not prg_name.strip():
            st.warning("프로그램명을 입력해 주세요.")
            return
        try:
            with st.spinner("구글 시트에 저장하는 중입니다..."):
                record_id = generate_record_id(SHEET_PROGRAM_LOG)
                date_str = prg_date.strftime("%Y-%m-%d")
                saved_photos = _save_attached_photos(cam_file, gal_files, record_id)
                record = {
                    "기록ID": record_id,
                    "진행일자": date_str,
                    "프로그램명": prg_name.strip(),
                    "영역구분": prg_domain,
                    "진행자코드": staff_code,
                    "참여_수급자목록": ", ".join(participants),
                    "진행내용_및_반응": prg_content.strip(),
                    "증빙사진_URL": ", ".join(saved_photos),
                    "평가영역코드": eval_code.strip() or "E4_급여제공",
                    "결재상태": "대기",
                }
                append_log_record(SHEET_PROGRAM_LOG, record)

            st.session_state["last_saved_info"] = {
                "log_label": "프로그램 일지",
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


def _render_form_safety(staff_codes: list[str], format_staff: Any) -> None:
    """③ 환경안전·소독 일지 입력 폼 (LOG_환경안전소독 헤더 자동 매핑)."""
    if st.session_state.pop("reset_safe_form", False):
        st.session_state["safe_result"] = ""
        st.session_state["safe_action"] = ""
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
        staff_code = (
            st.selectbox("👷 점검자 선택", staff_codes, format_func=format_staff, key="safe_stf")
            if staff_codes
            else st.text_input("👷 점검자코드", key="safe_stf_txt")
        )
        safe_status = st.radio("🚦 이상유무", SAFETY_STATUS_OPTIONS, horizontal=True, key="safe_status")

    st.markdown('<div class="section-heading">2. 점검항목 결과 및 조치내용</div>', unsafe_allow_html=True)
    _render_voice_badge()
    safe_result = st.text_area(
        "📋 점검항목 및 결과",
        height=120,
        placeholder="예) 소화기 압력 정상, 비상구 적치물 없음, 유도등 점등 양호, 거실 및 화장실 손잡이 소독함.",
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
                    context={"점검유형": safe_type, "이상유무": safe_status},
                )
            st.session_state["pending_safe_result"] = converted
            st.session_state["safe_ai_engine"] = engine
            st.rerun()

    if st.session_state.get("safe_ai_engine"):
        st.caption(f"✨ 변환 엔진: **{st.session_state['safe_ai_engine']}**")

    safe_action = st.text_area(
        "🔧 조치내용 (이상 발생 시 또는 예방 조치 사항)",
        height=90,
        placeholder="이상 없을 경우 비워두시거나 '특이사항 없음'으로 기록하세요.",
        key="safe_action",
    )

    cam_file, gal_files = _render_photo_capture_block("safe")

    eval_code = st.text_input("🏷️ 평가영역코드", value="E2_환경안전", key="safe_eval")

    if st.button("💾 환경안전·소독 일지 저장하기", type="primary", use_container_width=True):
        if not safe_result.strip():
            st.warning("점검항목 및 결과를 입력해 주세요.")
            return
        try:
            with st.spinner("구글 시트에 저장하는 중입니다..."):
                record_id = generate_record_id(SHEET_SAFETY_LOG)
                date_str = safe_date.strftime("%Y-%m-%d")
                saved_photos = _save_attached_photos(cam_file, gal_files, record_id)
                record = {
                    "기록ID": record_id,
                    "점검일자": date_str,
                    "점검유형": safe_type,
                    "점검자코드": staff_code,
                    "점검항목_결과": safe_result.strip(),
                    "이상유무": safe_status,
                    "조치내용": safe_action.strip(),
                    "증빙사진_URL": ", ".join(saved_photos),
                    "평가영역코드": eval_code.strip() or "E2_환경안전",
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


def _render_form_meeting(staff_codes: list[str], format_staff: Any) -> None:
    """④ 회의 및 교육 일지 입력 폼 (LOG_회의및교육 헤더 자동 매핑)."""
    if st.session_state.pop("reset_edu_form", False):
        st.session_state["edu_title"] = ""
        st.session_state["edu_content"] = ""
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

    st.markdown('<div class="section-heading">2. 주요내용 및 결정사항</div>', unsafe_allow_html=True)
    _render_voice_badge()
    edu_content = st.text_area(
        "📋 주요내용 및 결정사항",
        height=140,
        placeholder="예) 노인학대 신고 의무 및 예방 수칙 시청각 교육함. 현장 적용 방안 논의함.",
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
                    context={"구분": edu_type, "제목": edu_title},
                )
            st.session_state["pending_edu_content"] = converted
            st.session_state["edu_ai_engine"] = engine
            st.rerun()

    if st.session_state.get("edu_ai_engine"):
        st.caption(f"✨ 변환 엔진: **{st.session_state['edu_ai_engine']}**")

    cam_file, gal_files = _render_photo_capture_block("edu")

    eval_code = st.text_input("🏷️ 평가영역코드", value="E1_기관운영", key="edu_eval")

    if st.button("💾 회의 및 교육 일지 저장하기", type="primary", use_container_width=True):
        if not edu_title.strip():
            st.warning("제목 또는 안건을 입력해 주세요.")
            return
        try:
            with st.spinner("구글 시트에 저장하는 중입니다..."):
                record_id = generate_record_id(SHEET_MEETING_LOG)
                date_str = edu_date.strftime("%Y-%m-%d")
                saved_photos = _save_attached_photos(cam_file, gal_files, record_id)
                record = {
                    "기록ID": record_id,
                    "실시일자": date_str,
                    "구분": edu_type,
                    "제목_안건": edu_title.strip(),
                    "강사_주관자": edu_host.strip(),
                    "참석자_코드목록": ", ".join(attendees),
                    "주요내용_결정사항": edu_content.strip(),
                    "증빙자료_URL": ", ".join(saved_photos),
                    "평가영역코드": eval_code.strip() or "E1_기관운영",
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
# TAB 3: 공단평가 A4 서식 출력 & 시설장 원클릭 결재
# ==============================================================================
def render_tab_print_and_approve(all_logs: dict[str, pd.DataFrame]) -> None:
    approved_notice = st.session_state.pop("approved_notice", None)
    if approved_notice:
        st.success(approved_notice)

    top1, top2 = st.columns([4, 1])
    with top1:
        st.markdown('<div class="section-heading">🔎 출력·결재할 일지 선택 및 필터</div>', unsafe_allow_html=True)
    with top2:
        if st.button("🔄 목록 새로고침", key="tab3_refresh", use_container_width=True):
            clear_all_caches()
            st.rerun()

    selected_label = st.radio(
        "조회 일지 선택",
        options=list(LOG_SELECT_MAP.keys()),
        horizontal=True,
        label_visibility="collapsed",
        key="print_log_type_selector",
    )
    sheet_name = LOG_SELECT_MAP[selected_label]
    meta = LOG_SHEET_META[sheet_name]
    df = all_logs.get(sheet_name, pd.DataFrame()).copy()

    if df.empty:
        st.info(f"아직 `{meta['label']}`에 저장된 기록이 없습니다. 2번 탭에서 먼저 기록을 작성해 주세요.")
        return

    # 필터 옵션 구성
    valid_dates = df["_기준일자"].dropna().tolist() if "_기준일자" in df.columns else []
    today_kst = get_kst_now().date()
    default_start = min(valid_dates) if valid_dates else (today_kst - timedelta(days=7))
    default_end = max(valid_dates) if valid_dates else today_kst

    # 수급자 필터 (일일케어/프로그램일지에서 지원)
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

    # 필터링 적용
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

    date_col = meta["date_col"]
    if date_col in filtered.columns:
        filtered = filtered.sort_values(by=date_col, ascending=False).reset_index(drop=True)

    # 사진 첨부 여부 컬럼 추가 (표시용)
    photo_col = meta.get("photo_col")
    photo_flags: list[str] = []
    for _, row in filtered.iterrows():
        rid = str(row.get("기록ID", "")).strip()
        p_val = str(row.get(photo_col, "")).strip() if photo_col and photo_col in row else ""
        cnt = len(find_photos_for_record(rid, p_val))
        photo_flags.append(f"📸 {cnt}장" if cnt > 0 else "-")

    # 화면 표 표시 (내부 보조 컬럼 제외)
    visible_cols = [c for c in filtered.columns if not c.startswith("_") and not c.endswith("_bool")]
    display_df = filtered[visible_cols].copy()
    display_df["현장사진"] = photo_flags

    st.dataframe(display_df, use_container_width=True, hide_index=True, height=340)

    # 시설장 원클릭 결재 영역
    pending_df = (
        filtered[filtered["결재상태"].astype(str).str.strip() == "대기"]
        if "결재상태" in filtered.columns
        else pd.DataFrame()
    )
    st.markdown('<div class="section-heading">✍️ 시설장 원클릭 전자결재 (대기 → 승인)</div>', unsafe_allow_html=True)

    if pending_df.empty:
        st.info("✅ 현재 조회된 기록 중 미결재(`대기`) 건이 없습니다.")
    else:
        pending_ids = [
            str(rid).strip() for rid in pending_df["기록ID"].tolist() if str(rid).strip()
        ]
        # 라벨 가독성 향상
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
                        f"✅ 시설장 결재 완료: `{meta['label']}` **{updated_n}건**이 `대기` → `승인` 처리되었습니다."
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
                        f"✅ 시설장 일괄 결재 완료: `{meta['label']}` **{updated_n}건**이 `승인` 처리되었습니다."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"일괄 결재 중 오류가 발생했습니다: {exc}")

    # A4 평가 서식 출력 영역
    st.markdown(
        f'<div class="section-heading">🖨️ 공단 정기평가용 A4 서식 출력 ({meta["doc_title"]})</div>',
        unsafe_allow_html=True,
    )

    print_df = (
        filtered.sort_values(by=date_col, ascending=True).reset_index(drop=True)
        if date_col in filtered.columns
        else filtered.copy()
    )

    pr1, pr2 = st.columns([2, 1])
    with pr1:
        trigger_print = st.button(
            "🖨️ 공단 정기평가용 A4 결재 서식 인쇄 / PDF 저장",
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
        )
        fname = f"{meta['short']}_공단평가서식_{get_kst_now().strftime('%Y%m%d_%H%M')}.html"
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
        )
        st.caption(
            "💡 인쇄 창이 자동으로 열리지 않으면 아래 A4 미리보기 우측 상단의 **[🖨️ 인쇄 / PDF 저장]** 버튼을 눌러주세요."
        )
        components.html(a4_html, height=1020, scrolling=True)


# ==============================================================================
# MAIN
# ==============================================================================
def main() -> None:
    inject_premium_css()

    now_str = get_kst_now().strftime("%Y년 %m월 %d일 %H:%M KST")
    st.markdown(
        f"""
        <div class="saas-header">
            <div>
                <h1>🏥 요양원 스마트 전자문서 & 공단평가 시스템</h1>
                <p>6종 통합 시트 연동 · 법정 만료 경보 · AI 공식 문체 · 원클릭 결재 및 A4 서식</p>
            </div>
            <div class="saas-header-badge">🕒 {now_str}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3 = st.tabs(
        [
            "📊 통합 현황 & 만료 경보",
            "📝 현장 스마트 기록",
            "🖨️ 공단평가 A4 서식 출력 & 시설장 결재",
        ]
    )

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
        render_connection_error(exc)
        return

    with tab1:
        render_tab_dashboard(residents_df, staff_df, all_logs)

    with tab2:
        render_tab_smart_input(residents_df, staff_df)

    with tab3:
        render_tab_print_and_approve(all_logs)


if __name__ == "__main__":
    main()
