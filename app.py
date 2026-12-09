"""노인요양공동생활가정 일일 상태 및 케어 기록 / A4 평가 서식 웹앱 (1차 프로토타입)."""

from __future__ import annotations

import html
from datetime import date, timedelta

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from print_template import build_a4_print_html
from sheets_client import (
    SheetsConnectionError,
    append_care_log,
    clear_all_caches,
    get_kst_now,
    load_care_logs,
    load_residents,
    load_staff,
)

st.set_page_config(
    page_title="요양원 일일 케어 기록 & 평가 서식",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="collapsed",
)

MEAL_OPTIONS = ["전량", "1/2이상", "1/2미만", "거부"]
EXCRETION_OPTIONS = ["정상", "변비", "설사", "기저귀교체"]


def inject_custom_css() -> None:
    """50~60대 요양보호사 친화적(큰 글씨, 큰 터치 영역, 고대비) CSS를 적용합니다."""
    st.markdown(
        """
        <style>
        @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');

        html, body, [class*="css"] {
            font-family: 'Pretendard', 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif !important;
        }

        .block-container {
            max-width: 1080px;
            padding-top: 1.2rem !important;
            padding-bottom: 3rem !important;
        }

        /* 상단 헤더 배너 */
        .app-header {
            background: linear-gradient(135deg, #0F766E 0%, #115E59 100%);
            color: #FFFFFF;
            padding: 1.25rem 1.5rem;
            border-radius: 16px;
            margin-bottom: 1.1rem;
            box-shadow: 0 4px 14px rgba(15, 118, 110, 0.18);
        }
        .app-header h1 {
            margin: 0;
            font-size: 1.65rem !important;
            font-weight: 800 !important;
            color: #FFFFFF !important;
            letter-spacing: -0.02em;
        }
        .app-header p {
            margin: 0.35rem 0 0 0;
            font-size: 1.02rem;
            color: #CCFBF1;
            font-weight: 500;
        }

        /* 상단 2개 탭 크게/선명하게 */
        .stTabs [data-baseweb="tab-list"] {
            gap: 10px;
            background: #E2E8F0;
            padding: 6px;
            border-radius: 14px;
            margin-bottom: 1.2rem;
        }
        .stTabs [data-baseweb="tab"] {
            flex: 1;
            justify-content: center;
            min-height: 54px;
            border-radius: 10px;
            font-size: 1.12rem !important;
            font-weight: 700 !important;
            color: #334155 !important;
            background: transparent;
            padding: 10px 14px !important;
        }
        .stTabs [aria-selected="true"] {
            background: #FFFFFF !important;
            color: #0F766E !important;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.10);
        }

        /* 입력 라벨 크게 */
        label, .stSelectbox label, .stRadio > label, .stTextArea label, .stDateInput label {
            font-size: 1.12rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
            margin-bottom: 0.35rem !important;
        }

        /* 드롭다운 & 텍스트 입력 영역 크게 */
        div[data-baseweb="select"] > div {
            min-height: 52px !important;
            font-size: 1.1rem !important;
            border-radius: 12px !important;
            border: 1.5px solid #CBD5E1 !important;
            background-color: #FFFFFF !important;
        }
        textarea {
            font-size: 1.12rem !important;
            line-height: 1.6 !important;
            border-radius: 12px !important;
            border: 1.5px solid #CBD5E1 !important;
            padding: 14px !important;
            background-color: #FFFFFF !important;
        }

        /* 라디오 버튼을 터치하기 편한 큰 카드형 버튼으로 스타일링 */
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
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }
        div[role="radiogroup"] label:has(input:checked) {
            background: #F0FDFA !important;
            border-color: #0F766E !important;
            box-shadow: 0 0 0 2px rgba(15, 118, 110, 0.18);
        }
        div[role="radiogroup"] label p {
            font-size: 1.12rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
        }

        /* 체크박스 크게 */
        .stCheckbox {
            background: #FFFFFF;
            border: 1.5px solid #CBD5E1;
            border-radius: 12px;
            padding: 12px 16px;
            margin-bottom: 6px;
        }
        .stCheckbox label p {
            font-size: 1.12rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
        }

        /* 주요 액션 버튼 크게 */
        .stButton > button {
            min-height: 56px !important;
            font-size: 1.18rem !important;
            font-weight: 800 !important;
            border-radius: 14px !important;
            padding: 0.7rem 1.4rem !important;
        }
        .stDownloadButton > button {
            min-height: 52px !important;
            font-size: 1.05rem !important;
            font-weight: 700 !important;
            border-radius: 12px !important;
        }

        /* 어르신 주의사항 경고 박스 */
        .caution-box {
            background: #FFFBEB;
            border: 2.5px solid #D97706;
            border-left: 10px solid #DC2626;
            border-radius: 14px;
            padding: 1rem 1.25rem;
            margin: 0.6rem 0 1.2rem 0;
            box-shadow: 0 3px 10px rgba(217, 119, 6, 0.12);
        }
        .caution-title {
            font-size: 1.15rem;
            font-weight: 800;
            color: #991B1B;
            margin-bottom: 0.35rem;
            display: flex;
            align-items: center;
            gap: 6px;
        }
        .caution-body {
            font-size: 1.16rem;
            font-weight: 700;
            color: #1E293B;
            line-height: 1.55;
        }
        .caution-meta {
            margin-top: 0.45rem;
            font-size: 0.96rem;
            color: #475569;
            font-weight: 600;
        }

        /* 섹션 카드 */
        .section-title {
            font-size: 1.18rem;
            font-weight: 800;
            color: #0F766E;
            margin: 0.9rem 0 0.5rem 0;
            padding-bottom: 0.35rem;
            border-bottom: 2px solid #CCFBF1;
        }

        /* 알림 요약 카드 (탭 2) */
        .alert-summary-box {
            background: #FEF2F2;
            border: 2px solid #EF4444;
            border-radius: 14px;
            padding: 1rem 1.2rem;
            margin-bottom: 1rem;
        }
        .alert-summary-title {
            font-size: 1.12rem;
            font-weight: 800;
            color: #991B1B;
            margin-bottom: 0.45rem;
        }
        .alert-item {
            font-size: 1.02rem;
            color: #1E293B;
            padding: 4px 0;
            border-top: 1px dashed #FECACA;
        }
        .pill-nurse {
            display: inline-block;
            background: #DC2626;
            color: #FFFFFF;
            padding: 2px 8px;
            border-radius: 999px;
            font-size: 0.86rem;
            font-weight: 700;
            margin-right: 6px;
        }
        .pill-guard {
            display: inline-block;
            background: #D97706;
            color: #FFFFFF;
            padding: 2px 8px;
            border-radius: 999px;
            font-size: 0.86rem;
            font-weight: 700;
            margin-right: 6px;
        }

        /* 모바일 대응 */
        @media (max-width: 640px) {
            .app-header h1 {
                font-size: 1.38rem !important;
            }
            .stTabs [data-baseweb="tab"] {
                font-size: 1.0rem !important;
                min-height: 48px;
            }
            div[role="radiogroup"] label {
                flex: 1 1 44% !important;
                min-width: 0 !important;
                padding: 12px 10px !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_connection_error(err: SheetsConnectionError) -> None:
    """구글 시트 연결 오류 시 친절한 해결 안내를 표시합니다."""
    st.error(f"### ⚠️ 구글 시트 연결 확인이 필요합니다\n\n{err}")
    if st.button("🔄 구글 시트 다시 연결하기", type="primary"):
        clear_all_caches()
        st.rerun()


def render_tab_input(
    residents_df: pd.DataFrame,
    staff_df: pd.DataFrame,
) -> None:
    """탭 1: 일일 상태 및 케어 입력."""
    # 저장 직후 rerun 시 위젯 생성 전에 입력값 초기화
    if st.session_state.pop("reset_input_form", False):
        st.session_state["input_raw_note"] = ""
        st.session_state["input_need_nursing"] = False
        st.session_state["input_need_guardian"] = False

    # 방금 저장된 결과가 있으면 상단에 큰 성공 알림 표시
    last_saved = st.session_state.pop("last_saved_record", None)
    if last_saved:
        st.success(
            f"✅ **저장이 완료되었습니다!**\n\n"
            f"- **기록ID**: `{last_saved['기록ID']}`\n"
            f"- **작성일시**: {last_saved['작성일시']}\n"
            f"- **수급자 / 작성자**: {last_saved['수급자코드']} / {last_saved['작성자코드']}\n"
            f"- **평가영역코드**: `{last_saved['평가영역코드']}` | **결재상태**: `{last_saved['결재상태']}`"
        )

    # 1) 입소중 수급자 필터링
    active_residents = residents_df[
        residents_df["상태"].astype(str).str.strip() == "입소중"
    ].copy()
    resident_codes = [
        code for code in active_residents["수급자코드"].tolist() if str(code).strip()
    ]

    # 2) 재직 종사자 필터링
    active_staff = staff_df[
        staff_df["재직상태"].astype(str).str.strip() == "재직"
    ].copy()
    staff_codes = [
        code for code in active_staff["종사자코드"].tolist() if str(code).strip()
    ]
    staff_role_map = dict(
        zip(
            active_staff["종사자코드"].astype(str).str.strip(),
            active_staff["직종"].astype(str).str.strip(),
        )
    )

    if not resident_codes:
        st.warning(
            "`MASTER_수급자` 시트에 상태가 **'입소중'**인 수급자가 없습니다. "
            "시트 데이터를 확인해 주세요."
        )
        return

    if not staff_codes:
        st.warning(
            "`MASTER_종사자` 시트에 재직상태가 **'재직'**인 종사자가 없습니다. "
            "시트 데이터를 확인해 주세요."
        )
        return

    # 상단 기본 선택 (수급자 / 작성자)
    st.markdown('<div class="section-title">1. 어르신 및 작성자 선택</div>', unsafe_allow_html=True)
    col_res, col_stf = st.columns(2)
    with col_res:
        selected_resident = st.selectbox(
            "👴 어르신 선택 (입소중)",
            options=resident_codes,
            key="input_resident_code",
        )
    with col_stf:
        selected_staff = st.selectbox(
            "👩‍⚕️ 작성자 선택 (재직)",
            options=staff_codes,
            format_func=lambda code: (
                f"{code} ({staff_role_map.get(code, '')})"
                if staff_role_map.get(code, "")
                else code
            ),
            key="input_staff_code",
        )

    # 선택된 어르신의 주의사항_요약 경고 박스
    resident_row = active_residents[
        active_residents["수급자코드"] == selected_resident
    ].iloc[0]
    caution_text = str(resident_row.get("주의사항_요약", "")).strip()
    grade_text = str(resident_row.get("등급", "")).strip()
    contact_cycle = str(resident_row.get("보호자_연락주기", "")).strip()

    display_caution = (
        html.escape(caution_text).replace("\n", "<br>")
        if caution_text
        else "등록된 특이 주의사항이 없습니다."
    )
    meta_parts = []
    if grade_text:
        meta_parts.append(f"등급: {html.escape(grade_text)}")
    if contact_cycle:
        meta_parts.append(f"보호자 연락주기: {html.escape(contact_cycle)}")
    meta_html = (
        f'<div class="caution-meta">{"  |  ".join(meta_parts)}</div>'
        if meta_parts
        else ""
    )

    st.markdown(
        f"""
        <div class="caution-box">
            <div class="caution-title">🚨 [{html.escape(selected_resident)}] 어르신 주의사항</div>
            <div class="caution-body">{display_caution}</div>
            {meta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 입력 항목
    st.markdown('<div class="section-title">2. 식사 및 배설 상태</div>', unsafe_allow_html=True)
    meal_intake = st.radio(
        "🍚 식사 섭취량",
        options=MEAL_OPTIONS,
        horizontal=True,
        key="input_meal_intake",
    )

    excretion_status = st.radio(
        "🚻 배설 상태",
        options=EXCRETION_OPTIONS,
        horizontal=True,
        key="input_excretion_status",
    )

    st.markdown('<div class="section-title">3. 특이사항 및 연계 필요 여부</div>', unsafe_allow_html=True)
    raw_note = st.text_area(
        "🎙️ 특이사항 입력 (스마트폰 키보드의 마이크 버튼으로 말씀하시면 편합니다)",
        height=150,
        placeholder=(
            "예) 점심 식사 후 산책 중 기침을 두 번 하셨으나 발열은 없음. "
            "오후에 수분 섭취를 충분히 도와드림."
        ),
        key="input_raw_note",
    )

    col_chk1, col_chk2 = st.columns(2)
    with col_chk1:
        need_nursing = st.checkbox(
            "🩺 간호인계 필요 (간호사/간호조무사 확인 요청)",
            key="input_need_nursing",
        )
    with col_chk2:
        need_guardian = st.checkbox(
            "📞 보호자안내 필요 (보호자 연락 및 공유 필요)",
            key="input_need_guardian",
        )

    # 자동 태깅 미리보기 안내
    auto_eval_preview = (
        "E4_급여제공, E3_수급자권리" if need_guardian else "E4_급여제공"
    )
    st.caption(
        f"ℹ️ 저장 시 자동 반영: 평가영역코드 `{auto_eval_preview}` / 결재상태 `대기` / 한국시간(KST) 자동 기록"
    )

    st.markdown("")
    if st.button("💾 저장하기", type="primary", use_container_width=True):
        try:
            with st.spinner("구글 시트에 기록을 저장하는 중입니다..."):
                saved = append_care_log(
                    resident_code=selected_resident,
                    staff_code=selected_staff,
                    meal_intake=meal_intake,
                    excretion_status=excretion_status,
                    raw_note=raw_note,
                    need_nursing_handoff=need_nursing,
                    need_guardian_notice=need_guardian,
                )
            st.session_state["last_saved_record"] = saved
            st.session_state["reset_input_form"] = True
            st.rerun()
        except SheetsConnectionError as exc:
            render_connection_error(exc)
        except Exception as exc:
            st.error(f"저장 중 오류가 발생했습니다: {exc}")


def render_tab_records_and_print(logs_df: pd.DataFrame) -> None:
    """탭 2: 기록 조회 및 A4 평가 서식 출력."""
    top_col1, top_col2 = st.columns([4, 1])
    with top_col1:
        st.markdown('<div class="section-title">🔎 기록 조회 및 필터</div>', unsafe_allow_html=True)
    with top_col2:
        if st.button("🔄 새로고침", use_container_width=True):
            clear_all_caches()
            st.rerun()

    if logs_df.empty:
        st.info("아직 `LOG_일일상태및케어` 시트에 저장된 기록이 없습니다. 첫 번째 탭에서 기록을 입력해 주세요.")
        return

    # 1) 필터 UI
    valid_dates = logs_df["작성일자"].dropna().tolist()
    today_kst = get_kst_now().date()
    default_start = min(valid_dates) if valid_dates else (today_kst - timedelta(days=7))
    default_end = max(valid_dates) if valid_dates else today_kst

    resident_options = ["전체"] + sorted(
        [r for r in logs_df["수급자코드"].astype(str).str.strip().unique() if r]
    )

    # 평가영역코드 개별 토큰 추출 (예: "E4_급여제공, E3_수급자권리" -> 각각 선택 가능)
    eval_tokens: set[str] = set()
    for val in logs_df["평가영역코드"].astype(str):
        for token in val.split(","):
            cleaned = token.strip()
            if cleaned:
                eval_tokens.add(cleaned)
    eval_options = ["전체"] + sorted(eval_tokens)

    f_col1, f_col2, f_col3, f_col4 = st.columns([1.15, 1.15, 1.1, 1.3])
    with f_col1:
        start_date: date = st.date_input(
            "📅 시작일",
            value=default_start,
            key="filter_start_date",
        )
    with f_col2:
        end_date: date = st.date_input(
            "📅 종료일",
            value=default_end,
            key="filter_end_date",
        )
    with f_col3:
        selected_resident = st.selectbox(
            "👴 수급자별",
            options=resident_options,
            key="filter_resident",
        )
    with f_col4:
        selected_eval = st.selectbox(
            "🏷️ 평가영역코드별",
            options=eval_options,
            key="filter_eval_code",
        )

    # 2) 필터링 적용
    filtered = logs_df.copy()
    if start_date and end_date:
        # 작성일자 파싱이 된 행은 범위 필터, 파싱 실패 행은 제외
        filtered = filtered[
            filtered["작성일자"].notna()
            & (filtered["작성일자"] >= start_date)
            & (filtered["작성일자"] <= end_date)
        ]

    if selected_resident != "전체":
        filtered = filtered[
            filtered["수급자코드"].astype(str).str.strip() == selected_resident
        ]

    if selected_eval != "전체":
        filtered = filtered[
            filtered["평가영역코드"]
            .astype(str)
            .apply(
                lambda x: selected_eval
                in [t.strip() for t in x.split(",") if t.strip()]
            )
        ]

    # 최신 기록이 위로 오도록 정렬
    filtered = filtered.sort_values(by="작성일시", ascending=False).reset_index(drop=True)

    # 3) 간호인계_필요 / 보호자안내_필요 상단 요약 알림
    urgent_df = filtered[
        filtered["간호인계_필요_bool"] | filtered["보호자안내_필요_bool"]
    ]
    nursing_count = int(filtered["간호인계_필요_bool"].sum())
    guardian_count = int(filtered["보호자안내_필요_bool"].sum())

    if not urgent_df.empty:
        items_html = []
        for _, row in urgent_df.head(8).iterrows():
            badges = ""
            if row["간호인계_필요_bool"]:
                badges += '<span class="pill-nurse">간호인계</span>'
            if row["보호자안내_필요_bool"]:
                badges += '<span class="pill-guard">보호자안내</span>'
            note_preview = (
                str(row.get("특이사항_공식문체", "")).strip()
                or str(row.get("특이사항_음성원문", "")).strip()
                or "(특이사항 내용 없음)"
            )
            if len(note_preview) > 70:
                note_preview = note_preview[:70] + "..."
            items_html.append(
                f'<div class="alert-item">{badges} '
                f'<strong>{html.escape(str(row["수급자코드"]))}</strong> '
                f'({html.escape(str(row["작성일시"]))}) — '
                f'{html.escape(note_preview)}</div>'
            )
        extra_note = (
            f'<div class="alert-item" style="color:#64748B;">외 {len(urgent_df) - 8}건 더 있음</div>'
            if len(urgent_df) > 8
            else ""
        )
        st.markdown(
            f"""
            <div class="alert-summary-box">
                <div class="alert-summary-title">
                    🔔 확인 필요 알림: 간호인계 {nursing_count}건 / 보호자안내 {guardian_count}건 (총 {len(urgent_df)}건)
                </div>
                {"".join(items_html)}
                {extra_note}
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.info("현재 조회된 기록 중 간호인계 또는 보호자안내가 필요한 건은 없습니다.")

    # 4) 요약 지표
    m1, m2, m3 = st.columns(3)
    m1.metric("조회된 기록", f"{len(filtered)}건")
    m2.metric("간호인계 필요", f"{nursing_count}건")
    m3.metric("보호자안내 필요", f"{guardian_count}건")

    # 5) 표 출력
    display_df = pd.DataFrame(
        {
            "작성일시": filtered["작성일시"],
            "수급자코드": filtered["수급자코드"],
            "작성자코드": filtered["작성자코드"],
            "식사": filtered["식사_섭취량"],
            "배설": filtered["배설_상태"],
            "특이사항": filtered.apply(
                lambda r: (
                    str(r["특이사항_공식문체"]).strip()
                    or str(r["특이사항_음성원문"]).strip()
                ),
                axis=1,
            ),
            "간호인계": filtered["간호인계_필요_bool"].map(
                {True: "✅ 필요", False: "-"}
            ),
            "보호자안내": filtered["보호자안내_필요_bool"].map(
                {True: "✅ 필요", False: "-"}
            ),
            "평가영역코드": filtered["평가영역코드"],
            "결재상태": filtered["결재상태"],
        }
    )

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        height=380,
    )

    # 6) A4 평가 서식 인쇄 / PDF 저장
    st.markdown('<div class="section-title">🖨️ 공단 정기평가용 A4 결재 서식</div>', unsafe_allow_html=True)

    # 인쇄용은 날짜 오름차순(시간순)으로 정렬하여 서식에 보기 좋게 출력
    print_df = filtered.sort_values(by="작성일시", ascending=True).reset_index(drop=True)

    btn_col1, btn_col2 = st.columns([2, 1])
    with btn_col1:
        trigger_print = st.button(
            "🖨️ A4 평가 서식 인쇄 / PDF 저장",
            type="primary",
            use_container_width=True,
        )
    with btn_col2:
        download_html = build_a4_print_html(
            df=print_df,
            start_date=start_date,
            end_date=end_date,
            selected_resident=selected_resident,
            selected_eval_code=selected_eval,
            auto_print=False,
        )
        filename = f"일일상태변화_급여제공기록지_{get_kst_now().strftime('%Y%m%d_%H%M')}.html"
        st.download_button(
            "📥 서식 HTML 파일 저장",
            data=download_html.encode("utf-8"),
            file_name=filename,
            mime="text/html",
            use_container_width=True,
        )

    if trigger_print:
        st.session_state["show_a4_preview"] = True
        st.session_state["a4_auto_print"] = True

    if st.session_state.get("show_a4_preview", False):
        auto_print_now = st.session_state.pop("a4_auto_print", False)
        a4_html = build_a4_print_html(
            df=print_df,
            start_date=start_date,
            end_date=end_date,
            selected_resident=selected_resident,
            selected_eval_code=selected_eval,
            auto_print=auto_print_now,
        )
        st.caption(
            "💡 인쇄 창이 자동으로 열리지 않으면 아래 서식 상단의 **[🖨️ 인쇄 / PDF 저장]** 버튼을 눌러주세요."
        )
        components.html(a4_html, height=960, scrolling=True)


def main() -> None:
    inject_custom_css()

    now_str = get_kst_now().strftime("%Y년 %m월 %d일 (%H:%M KST)")
    st.markdown(
        f"""
        <div class="app-header">
            <h1>🏥 요양원 일일 상태 및 케어 기록 시스템</h1>
            <p>현장 간편 입력 · 공단 정기평가 A4 결재 서식 출력 &nbsp;|&nbsp; {now_str}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab1, tab2 = st.tabs(
        [
            "📝 일일 상태 및 케어 입력",
            "🖨️ 기록 조회 및 A4 평가 서식 출력",
        ]
    )

    try:
        with st.spinner("구글 시트 데이터를 불러오는 중입니다..."):
            residents_df = load_residents()
            staff_df = load_staff()
            logs_df = load_care_logs()
    except SheetsConnectionError as exc:
        render_connection_error(exc)
        return

    with tab1:
        render_tab_input(residents_df, staff_df)

    with tab2:
        render_tab_records_and_print(logs_df)


if __name__ == "__main__":
    main()
