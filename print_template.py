"""공단 정기평가 제출용 A4 결재 서식 & 현장 증빙 사진대지 HTML 생성 모듈."""

from __future__ import annotations

import base64
import html
from datetime import date
from pathlib import Path

import pandas as pd

from sheets_client import (
    LOG_SHEET_META,
    SHEET_CARE_LOG,
    SHEET_MEETING_LOG,
    SHEET_PROGRAM_LOG,
    SHEET_SAFETY_LOG,
    find_photos_for_record,
    get_kst_now,
    parse_bool,
)


def _esc(val: object) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    return html.escape(str(val)).replace("\n", "<br>")


def _image_to_data_uri(path: Path) -> str | None:
    """로컬 이미지 파일을 HTML 내장용 base64 Data URI로 변환합니다."""
    try:
        raw = path.read_bytes()
        ext = path.suffix.lower().lstrip(".")
        mime = "jpeg" if ext in ("jpg", "jpeg") else ext
        b64 = base64.b64encode(raw).decode("ascii")
        return f"data:image/{mime};base64,{b64}"
    except Exception:
        return None


def _build_table_for_log(
    sheet_name: str,
    df: pd.DataFrame,
    facility_profile: dict[str, object] | None = None,
) -> str:
    """4종 일지 및 기관 유형별 최적화된 A4 본문 표 HTML을 생성합니다."""
    mode = str(facility_profile.get("mode", "residential")) if facility_profile else "residential"

    if sheet_name == SHEET_CARE_LOG:
        if mode == "day_care":
            col_meal_hdr = "중식·간식"
            col_excr_hdr = "배설·지원"
            col_note_hdr = "송영 확인 · 인지/신체활동 및 상태변화 기록"
        elif mode == "home_visit":
            col_meal_hdr = "식사관찰"
            col_excr_hdr = "배설관찰"
            col_note_hdr = "급여종류 · 제공시간 · 주요 지원영역 및 특이사항"
        else:
            col_meal_hdr = "식사"
            col_excr_hdr = "배설"
            col_note_hdr = "24시간 생활케어 · 특이사항 및 급여제공 내용"

        thead = f"""
        <tr>
            <th style="width:5%;">No</th>
            <th style="width:13%;">작성일시</th>
            <th style="width:12%;">수급자<br>(작성자)</th>
            <th style="width:8%;">{col_meal_hdr}</th>
            <th style="width:9%;">{col_excr_hdr}</th>
            <th style="width:33%;">{col_note_hdr}</th>
            <th style="width:13%;">평가영역</th>
            <th style="width:7%;">결재</th>
        </tr>
        """
        rows_parts: list[str] = []
        if df.empty:
            rows_parts.append('<tr><td colspan="8" class="empty-cell">조회된 기록이 없습니다.</td></tr>')
        else:
            for idx, (_, row) in enumerate(df.iterrows(), start=1):
                note = str(row.get("특이사항_공식문체", "")).strip() or str(row.get("특이사항_음성원문", "")).strip() or "-"
                badges: list[str] = []
                if parse_bool(row.get("간호인계_필요", False)):
                    badges.append('<span class="badge badge-red">간호인계</span>')
                if parse_bool(row.get("보호자안내_필요", False)):
                    badges.append('<span class="badge badge-amber">보호자안내</span>')
                badge_html = f'<div class="badge-wrap">{"".join(badges)}</div>' if badges else ""

                dt_raw = str(row.get("작성일시", "")).strip()
                if " " in dt_raw:
                    d_part, t_part = dt_raw.split(" ", 1)
                    dt_disp = f"{_esc(d_part)}<br><span class='sub-txt'>{_esc(t_part[:5])}</span>"
                else:
                    dt_disp = _esc(dt_raw)

                rows_parts.append(
                    f"""
                    <tr>
                        <td class="tc">{idx}</td>
                        <td class="tc">{dt_disp}</td>
                        <td class="tc"><strong>{_esc(row.get("수급자코드", ""))}</strong><br><span class="sub-txt">{_esc(row.get("작성자코드", ""))}</span></td>
                        <td class="tc">{_esc(row.get("식사_섭취량", ""))}</td>
                        <td class="tc">{_esc(row.get("배설_상태", ""))}</td>
                        <td class="tl vt">{_esc(note)}{badge_html}</td>
                        <td class="tc small-txt">{_esc(row.get("평가영역코드", ""))}</td>
                        <td class="tc">{_esc(row.get("결재상태", ""))}</td>
                    </tr>
                    """
                )
        return f"<table class='records-table'><thead>{thead}</thead><tbody>{''.join(rows_parts)}</tbody></table>"

    if sheet_name == SHEET_PROGRAM_LOG:
        thead = """
        <tr>
            <th style="width:5%;">No</th>
            <th style="width:11%;">진행일자</th>
            <th style="width:15%;">프로그램명<br>(영역구분)</th>
            <th style="width:10%;">진행자</th>
            <th style="width:14%;">참여 수급자</th>
            <th style="width:28%;">진행내용 및 어르신 반응</th>
            <th style="width:10%;">평가영역</th>
            <th style="width:7%;">결재</th>
        </tr>
        """
        rows_parts = []
        if df.empty:
            rows_parts.append('<tr><td colspan="8" class="empty-cell">조회된 기록이 없습니다.</td></tr>')
        else:
            for idx, (_, row) in enumerate(df.iterrows(), start=1):
                rows_parts.append(
                    f"""
                    <tr>
                        <td class="tc">{idx}</td>
                        <td class="tc">{_esc(row.get("진행일자", ""))}</td>
                        <td class="tc"><strong>{_esc(row.get("프로그램명", ""))}</strong><br><span class="sub-txt">{_esc(row.get("영역구분", ""))}</span></td>
                        <td class="tc">{_esc(row.get("진행자코드", ""))}</td>
                        <td class="tl">{_esc(row.get("참여_수급자목록", ""))}</td>
                        <td class="tl vt">{_esc(row.get("진행내용_및_반응", ""))}</td>
                        <td class="tc small-txt">{_esc(row.get("평가영역코드", ""))}</td>
                        <td class="tc">{_esc(row.get("결재상태", ""))}</td>
                    </tr>
                    """
                )
        return f"<table class='records-table'><thead>{thead}</thead><tbody>{''.join(rows_parts)}</tbody></table>"

    if sheet_name == SHEET_SAFETY_LOG:
        thead = """
        <tr>
            <th style="width:5%;">No</th>
            <th style="width:11%;">점검일자</th>
            <th style="width:12%;">점검유형<br>(점검자)</th>
            <th style="width:9%;">이상유무</th>
            <th style="width:27%;">점검항목 및 결과</th>
            <th style="width:19%;">조치내용</th>
            <th style="width:10%;">평가영역</th>
            <th style="width:7%;">결재</th>
        </tr>
        """
        rows_parts = []
        if df.empty:
            rows_parts.append('<tr><td colspan="8" class="empty-cell">조회된 기록이 없습니다.</td></tr>')
        else:
            for idx, (_, row) in enumerate(df.iterrows(), start=1):
                status_val = str(row.get("이상유무", "")).strip()
                badge_cls = "badge-green" if status_val in ("양호", "정상", "이상없음") else "badge-red"
                rows_parts.append(
                    f"""
                    <tr>
                        <td class="tc">{idx}</td>
                        <td class="tc">{_esc(row.get("점검일자", ""))}</td>
                        <td class="tc"><strong>{_esc(row.get("점검유형", ""))}</strong><br><span class="sub-txt">{_esc(row.get("점검자코드", ""))}</span></td>
                        <td class="tc"><span class="badge {badge_cls}">{_esc(status_val or "-")}</span></td>
                        <td class="tl vt">{_esc(row.get("점검항목_결과", ""))}</td>
                        <td class="tl vt">{_esc(row.get("조치내용", "") or "-")}</td>
                        <td class="tc small-txt">{_esc(row.get("평가영역코드", ""))}</td>
                        <td class="tc">{_esc(row.get("결재상태", ""))}</td>
                    </tr>
                    """
                )
        return f"<table class='records-table'><thead>{thead}</thead><tbody>{''.join(rows_parts)}</tbody></table>"

    if sheet_name == SHEET_MEETING_LOG:
        thead = """
        <tr>
            <th style="width:5%;">No</th>
            <th style="width:11%;">실시일자</th>
            <th style="width:15%;">제목 / 안건<br>(구분)</th>
            <th style="width:11%;">강사·주관자</th>
            <th style="width:14%;">참석자</th>
            <th style="width:27%;">주요내용 및 결정사항</th>
            <th style="width:10%;">평가영역</th>
            <th style="width:7%;">결재</th>
        </tr>
        """
        rows_parts = []
        if df.empty:
            rows_parts.append('<tr><td colspan="8" class="empty-cell">조회된 기록이 없습니다.</td></tr>')
        else:
            for idx, (_, row) in enumerate(df.iterrows(), start=1):
                rows_parts.append(
                    f"""
                    <tr>
                        <td class="tc">{idx}</td>
                        <td class="tc">{_esc(row.get("실시일자", ""))}</td>
                        <td class="tc"><strong>{_esc(row.get("제목_안건", ""))}</strong><br><span class="sub-txt">{_esc(row.get("구분", ""))}</span></td>
                        <td class="tc">{_esc(row.get("강사_주관자", ""))}</td>
                        <td class="tl">{_esc(row.get("참석자_코드목록", ""))}</td>
                        <td class="tl vt">{_esc(row.get("주요내용_결정사항", ""))}</td>
                        <td class="tc small-txt">{_esc(row.get("평가영역코드", ""))}</td>
                        <td class="tc">{_esc(row.get("결재상태", ""))}</td>
                    </tr>
                    """
                )
        return f"<table class='records-table'><thead>{thead}</thead><tbody>{''.join(rows_parts)}</tbody></table>"

    return "<p>지원하지 않는 서식 유형입니다.</p>"


def _build_photo_grid_html(sheet_name: str, df: pd.DataFrame) -> str:
    """조회된 기록에 첨부된 현장 사진을 A4 하단 [현장 증빙 사진대지] 격자로 생성합니다."""
    if df.empty:
        return ""

    meta = LOG_SHEET_META.get(sheet_name, {})
    photo_col = meta.get("photo_col")
    date_col = meta.get("date_col", "작성일시")

    photo_cards: list[str] = []
    for _, row in df.iterrows():
        rid = str(row.get("기록ID", "")).strip()
        photo_field = str(row.get(photo_col, "")).strip() if photo_col and photo_col in row else ""
        photos = find_photos_for_record(rid, photo_field)
        if not photos:
            continue

        # 캡션용 라벨 구성
        date_txt = str(row.get(date_col, "")).strip()
        subject = (
            str(row.get("수급자코드", "")).strip()
            or str(row.get("프로그램명", "")).strip()
            or str(row.get("점검유형", "")).strip()
            or str(row.get("제목_안건", "")).strip()
            or rid
        )
        for p_idx, p_path in enumerate(photos, start=1):
            uri = _image_to_data_uri(p_path)
            if not uri:
                continue
            photo_cards.append(
                f"""
                <div class="photo-card">
                    <div class="photo-img-wrap">
                        <img src="{uri}" alt="{_esc(subject)}" />
                    </div>
                    <div class="photo-caption">
                        <strong>[{_esc(subject)}]</strong> ({_esc(date_txt)})<br/>
                        <span class="sub-txt">기록ID: {_esc(rid)} · 사진 #{p_idx}</span>
                    </div>
                </div>
                """
            )

    if not photo_cards:
        return ""

    return f"""
    <div class="photo-section">
        <div class="photo-section-title">📸 현장 증빙 사진대지 (총 {len(photo_cards)}매)</div>
        <div class="photo-grid">
            {"".join(photo_cards)}
        </div>
    </div>
    """


def build_a4_print_html(
    sheet_name: str,
    df: pd.DataFrame,
    start_date: date | None,
    end_date: date | None,
    filter_subject: str = "전체",
    filter_status: str = "전체",
    auto_print: bool = True,
    facility_name: str = "노인요양공동생활가정",
    facility_profile: dict[str, object] | None = None,
) -> str:
    """4종 일지 + 4대 기관 유형 맞춤형 공단 정기평가 제출용 A4 결재 서식 HTML을 생성합니다."""
    meta = LOG_SHEET_META.get(sheet_name, {})
    if facility_profile:
        doc_titles = facility_profile.get("doc_titles", {})
        doc_subtitles = facility_profile.get("doc_subtitles", {})
        doc_title = (
            doc_titles.get(sheet_name)
            if isinstance(doc_titles, dict) and sheet_name in doc_titles
            else meta.get("doc_title", "장기요양기관 급여제공 기록지")
        )
        doc_subtitle = (
            doc_subtitles.get(sheet_name)
            if isinstance(doc_subtitles, dict) and sheet_name in doc_subtitles
            else meta.get("doc_subtitle", "장기요양기관 정기평가 기록서식")
        )
        org_type_text = f"{facility_profile.get('short_name', '장기요양기관')} ({facility_profile.get('benefit_type', '장기요양급여')})"
    else:
        doc_title = meta.get("doc_title", "장기요양기관 급여제공 기록지")
        doc_subtitle = meta.get("doc_subtitle", "장기요양기관 정기평가 기록서식")
        org_type_text = "장기요양기관"

    clean_org_name = (facility_name or "").strip() or "장기요양기관"
    printed_at = get_kst_now().strftime("%Y-%m-%d %H:%M")

    if start_date and end_date:
        period_text = f"{start_date.strftime('%Y-%m-%d')} ~ {end_date.strftime('%Y-%m-%d')}"
    else:
        period_text = "전체 기간"

    approved_cnt = 0
    pending_cnt = 0
    if not df.empty and "결재상태" in df.columns:
        statuses = df["결재상태"].astype(str).str.strip()
        approved_cnt = int(statuses.isin(["승인", "완료"]).sum())
        pending_cnt = int((statuses == "대기").sum())

    table_html = _build_table_for_log(sheet_name, df, facility_profile=facility_profile)
    photo_section_html = _build_photo_grid_html(sheet_name, df)

    auto_print_js = (
        """
        window.addEventListener('load', function() {
            setTimeout(function() {
                window.focus();
                window.print();
            }, 350);
        });
        """
        if auto_print
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<title>{_esc(doc_title)}</title>
<style>
    @page {{
        size: A4 portrait;
        margin: 12mm 11mm 12mm 11mm;
    }}

    * {{
        box-sizing: border-box;
    }}

    body {{
        margin: 0;
        padding: 16px;
        background: #E2E8F0;
        color: #111827;
        font-family: "Malgun Gothic", "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
        font-size: 11px;
        line-height: 1.45;
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
    }}

    .toolbar {{
        max-width: 210mm;
        margin: 0 auto 12px auto;
        display: flex;
        justify-content: space-between;
        align-items: center;
        background: linear-gradient(135deg, #1E3A5F 0%, #0F766E 100%);
        color: #FFFFFF;
        padding: 10px 16px;
        border-radius: 10px;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.16);
    }}

    .toolbar-text {{
        font-size: 13px;
        font-weight: 600;
    }}

    .print-btn {{
        background: #FFFFFF;
        color: #1E3A5F;
        border: none;
        border-radius: 8px;
        padding: 9px 18px;
        font-size: 13.5px;
        font-weight: 800;
        cursor: pointer;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.15);
    }}

    .print-btn:hover {{
        background: #F0FDFA;
    }}

    .sheet {{
        width: 210mm;
        min-height: 297mm;
        margin: 0 auto;
        background: #FFFFFF;
        padding: 13mm 11mm;
        box-shadow: 0 4px 18px rgba(15, 23, 42, 0.14);
    }}

    .doc-header {{
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        gap: 12px;
        margin-bottom: 12px;
        border-bottom: 2.5px solid #1E3A5F;
        padding-bottom: 10px;
    }}

    .title-area {{
        flex: 1;
        padding-top: 4px;
    }}

    .doc-subtitle {{
        font-size: 10px;
        color: #475569;
        margin-bottom: 4px;
        letter-spacing: 0.3px;
    }}

    .doc-title {{
        font-size: 20px;
        font-weight: 800;
        letter-spacing: 0.8px;
        color: #0F172A;
        margin: 0;
    }}

    .approval-table {{
        border-collapse: collapse;
        width: 78mm;
        table-layout: fixed;
    }}

    .approval-table th,
    .approval-table td {{
        border: 1px solid #1E293B;
        text-align: center;
        vertical-align: middle;
    }}

    .approval-table .appr-label {{
        width: 9mm;
        background: #F1F5F9;
        font-weight: 700;
        font-size: 11px;
        line-height: 1.5;
    }}

    .approval-table .appr-role {{
        height: 7mm;
        background: #F8FAFC;
        font-weight: 700;
        font-size: 11px;
    }}

    .approval-table .appr-sign {{
        height: 16mm;
        font-size: 9.5px;
        color: #94A3B8;
        vertical-align: bottom;
        padding-bottom: 3px;
    }}

    .meta-table {{
        width: 100%;
        border-collapse: collapse;
        margin-bottom: 12px;
        font-size: 10.5px;
    }}

    .meta-table th,
    .meta-table td {{
        border: 1px solid #94A3B8;
        padding: 5px 8px;
    }}

    .meta-table th {{
        background: #F1F5F9;
        font-weight: 700;
        color: #1E293B;
        width: 13%;
        text-align: center;
    }}

    .meta-table td {{
        width: 20.3%;
    }}

    .records-table {{
        width: 100%;
        border-collapse: collapse;
        table-layout: fixed;
        font-size: 10.5px;
    }}

    .records-table thead {{
        display: table-header-group;
    }}

    .records-table tr {{
        page-break-inside: avoid;
        break-inside: avoid;
    }}

    .records-table th,
    .records-table td {{
        border: 1px solid #475569;
        padding: 6px 5px;
        vertical-align: middle;
        word-break: break-word;
    }}

    .records-table th {{
        background: #E2E8F0;
        color: #0F172A;
        font-weight: 700;
        text-align: center;
    }}

    .tc {{ text-align: center; }}
    .tl {{ text-align: left; }}
    .vt {{ vertical-align: top !important; }}
    .small-txt {{ font-size: 9.5px; }}
    .sub-txt {{ font-size: 9.2px; color: #475569; font-weight: 400; }}
    .empty-cell {{ text-align: center; padding: 26px; color: #64748B; }}

    .badge-wrap {{
        margin-top: 4px;
        display: flex;
        flex-wrap: wrap;
        gap: 4px;
    }}

    .badge {{
        display: inline-block;
        padding: 1px 6px;
        border-radius: 3px;
        font-size: 9.2px;
        font-weight: 700;
    }}

    .badge-red {{ background: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; }}
    .badge-amber {{ background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; }}
    .badge-green {{ background: #DCFCE7; color: #166534; border: 1px solid #86EFAC; }}

    /* 현장 증빙 사진대지 */
    .photo-section {{
        margin-top: 16px;
        page-break-inside: avoid;
    }}

    .photo-section-title {{
        font-size: 12.5px;
        font-weight: 800;
        color: #1E3A5F;
        border-left: 4px solid #0F766E;
        padding-left: 8px;
        margin-bottom: 10px;
    }}

    .photo-grid {{
        display: grid;
        grid-template-columns: repeat(2, 1fr);
        gap: 10px;
    }}

    .photo-card {{
        border: 1px solid #94A3B8;
        border-radius: 6px;
        overflow: hidden;
        background: #FFFFFF;
        page-break-inside: avoid;
        break-inside: avoid;
    }}

    .photo-img-wrap {{
        height: 54mm;
        background: #F8FAFC;
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
        border-bottom: 1px solid #CBD5E1;
    }}

    .photo-img-wrap img {{
        max-width: 100%;
        max-height: 100%;
        object-fit: contain;
    }}

    .photo-caption {{
        padding: 6px 8px;
        font-size: 10px;
        text-align: center;
        color: #1E293B;
    }}

    /* 하단 기관 직인 영역 */
    .doc-footer {{
        margin-top: 18px;
        border-top: 1.5px solid #CBD5E1;
        padding-top: 10px;
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
    }}

    .footer-note {{
        font-size: 9.8px;
        color: #64748B;
        line-height: 1.5;
    }}

    .seal-box {{
        display: flex;
        align-items: center;
        gap: 10px;
    }}

    .seal-text {{
        font-size: 12px;
        font-weight: 800;
        color: #0F172A;
        letter-spacing: 1px;
    }}

    .seal-stamp {{
        width: 18mm;
        height: 18mm;
        border: 1.5px dashed #DC2626;
        border-radius: 4px;
        display: flex;
        align-items: center;
        justify-content: center;
        text-align: center;
        font-size: 9.5px;
        font-weight: 700;
        color: #DC2626;
        line-height: 1.2;
    }}

    @media print {{
        body {{
            background: #FFFFFF;
            padding: 0;
        }}
        .no-print {{
            display: none !important;
        }}
        .sheet {{
            width: 100%;
            min-height: auto;
            margin: 0;
            padding: 0;
            box-shadow: none;
        }}
    }}
</style>
</head>
<body>
    <div class="toolbar no-print">
        <div class="toolbar-text">
            📄 공단 정기평가 제출용 A4 결재 서식 미리보기 (인쇄 창에서 'PDF로 저장' 가능)
        </div>
        <button class="print-btn" onclick="window.focus(); window.print();">
            🖨️ 인쇄 / PDF 저장
        </button>
    </div>

    <div class="sheet">
        <div class="doc-header">
            <div class="title-area">
                <div class="doc-subtitle">{_esc(doc_subtitle)}</div>
                <h1 class="doc-title">{_esc(doc_title)}</h1>
            </div>
            <table class="approval-table">
                <tr>
                    <th rowspan="2" class="appr-label">결<br>재</th>
                    <th class="appr-role">담당</th>
                    <th class="appr-role">팀장</th>
                    <th class="appr-role">시설장</th>
                </tr>
                <tr>
                    <td class="appr-sign">(인)</td>
                    <td class="appr-sign">(인)</td>
                    <td class="appr-sign">(인)</td>
                </tr>
            </table>
        </div>

        <table class="meta-table">
            <tr>
                <th>기관명</th>
                <td><strong>{_esc(clean_org_name)}</strong></td>
                <th>기관 유형</th>
                <td colspan="3">{_esc(org_type_text)}</td>
            </tr>
            <tr>
                <th>조회 기간</th>
                <td>{_esc(period_text)}</td>
                <th>조회 대상</th>
                <td>{_esc(filter_subject)}</td>
                <th>결재 필터</th>
                <td>{_esc(filter_status)}</td>
            </tr>
            <tr>
                <th>총 기록 건수</th>
                <td><strong>{len(df)}건</strong></td>
                <th>결재 현황</th>
                <td>승인/완료 {approved_cnt}건 · 대기 {pending_cnt}건</td>
                <th>출력 일시</th>
                <td>{_esc(printed_at)}</td>
            </tr>
        </table>

        {table_html}

        {photo_section_html}

        <div class="doc-footer">
            <div class="footer-note">
                ※ 본 서식은 국민건강보험공단 장기요양기관 정기평가 증빙자료로 보관·제출됩니다.<br/>
                ※ 출력일시: {_esc(printed_at)}
            </div>
            <div class="seal-box">
                <div class="seal-text">{_esc(clean_org_name)} 시설장</div>
                <div class="seal-stamp">기관<br/>직인</div>
            </div>
        </div>
    </div>

    <script>
        {auto_print_js}
    </script>
</body>
</html>
"""


def build_audit_report_a4_html(
    audit_result: dict[str, object],
    facility_name: str,
    facility_profile: dict[str, object],
    auto_print: bool = True,
) -> str:
    """AI 공단 평가·현지조사 사전 모의감사 진단 보고서 A4 인쇄용 HTML 생성."""
    printed_at = get_kst_now().strftime("%Y-%m-%d %H:%M")
    clean_org = (facility_name or "").strip() or "사랑이 넘치는 요양원"
    org_type = f"{facility_profile.get('short_name', '장기요양기관')} ({facility_profile.get('benefit_type', '장기요양급여')})"

    score = audit_result.get("score", 0)
    grade_label = audit_result.get("grade_label", "")
    summary = audit_result.get("summary", "")
    engine = audit_result.get("engine", "")
    period_label = audit_result.get("period_label", "")
    total_checked = audit_result.get("total_checked", 0)

    high_risks = audit_result.get("high_risks") or []
    medium_risks = audit_result.get("medium_risks") or []
    good_points = audit_result.get("good_points") or []

    def render_risk_rows(items: list, level_badge: str) -> str:
        if not items:
            return ""
        parts = []
        for it in items:
            if isinstance(it, dict):
                parts.append(
                    f"""
                    <tr>
                        <td class="tc">{level_badge}</td>
                        <td class="tc"><strong>{_esc(it.get('category', ''))}</strong><br/><span class="sub-txt">{_esc(it.get('target', ''))}</span></td>
                        <td class="tl">{_esc(it.get('detail', ''))}</td>
                        <td class="tl">{_esc(it.get('suggestion', ''))}</td>
                    </tr>
                    """
                )
        return "\n".join(parts)

    risk_rows_html = render_risk_rows(
        high_risks, '<span class="badge badge-red">🔴 즉시 보완</span>'
    ) + render_risk_rows(
        medium_risks, '<span class="badge badge-amber">🟠 주의</span>'
    )
    if not risk_rows_html.strip():
        risk_rows_html = '<tr><td colspan="4" class="empty-cell">적발된 위험·주의 항목이 없습니다. (매우 양호)</td></tr>'

    good_li = "".join(f"<li>{_esc(g)}</li>" for g in good_points) or "<li>전반적인 기록 관리가 양호합니다.</li>"

    auto_print_js = (
        """
        window.addEventListener('load', function() {
            setTimeout(function() { window.focus(); window.print(); }, 350);
        });
        """
        if auto_print
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<title>AI 공단 평가·현지조사 사전 모의감사 진단 보고서</title>
<style>
    @page {{ size: A4 portrait; margin: 12mm 11mm; }}
    * {{ box-sizing: border-box; }}
    body {{
        margin: 0; padding: 16px; background: #E2E8F0; color: #111827;
        font-family: "Malgun Gothic", "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
        font-size: 11px; line-height: 1.5;
        -webkit-print-color-adjust: exact; print-color-adjust: exact;
    }}
    .toolbar {{
        max-width: 210mm; margin: 0 auto 12px auto;
        display: flex; justify-content: space-between; align-items: center;
        background: linear-gradient(135deg, #312E81 0%, #0F766E 100%);
        color: #FFFFFF; padding: 10px 16px; border-radius: 10px;
    }}
    .print-btn {{
        background: #FFFFFF; color: #1E3A5F; border: none; border-radius: 8px;
        padding: 9px 18px; font-size: 13.5px; font-weight: 800; cursor: pointer;
    }}
    .sheet {{
        width: 210mm; min-height: 297mm; margin: 0 auto; background: #FFFFFF;
        padding: 13mm 11mm; box-shadow: 0 4px 18px rgba(15, 23, 42, 0.14);
    }}
    .doc-header {{
        display: flex; justify-content: space-between; align-items: flex-start;
        border-bottom: 2.5px solid #1E3A5F; padding-bottom: 10px; margin-bottom: 12px;
    }}
    .doc-subtitle {{ font-size: 10px; color: #475569; margin-bottom: 4px; }}
    .doc-title {{ font-size: 19px; font-weight: 800; color: #0F172A; margin: 0; }}
    .approval-table {{ border-collapse: collapse; width: 76mm; table-layout: fixed; }}
    .approval-table th, .approval-table td {{ border: 1px solid #1E293B; text-align: center; }}
    .approval-table .appr-label {{ width: 9mm; background: #F1F5F9; font-weight: 700; }}
    .approval-table .appr-role {{ height: 7mm; background: #F8FAFC; font-weight: 700; }}
    .approval-table .appr-sign {{ height: 15mm; font-size: 9.5px; color: #94A3B8; vertical-align: bottom; padding-bottom: 3px; }}
    .score-banner {{
        display: flex; align-items: center; justify-content: space-between; gap: 16px;
        background: #F8FAFC; border: 1.5px solid #1E3A5F; border-radius: 10px;
        padding: 12px 16px; margin-bottom: 14px;
    }}
    .score-num {{ font-size: 28px; font-weight: 900; color: #0F766E; white-space: nowrap; }}
    .score-summary {{ font-size: 11.2px; color: #1E293B; }}
    .records-table {{ width: 100%; border-collapse: collapse; table-layout: fixed; margin-bottom: 14px; }}
    .records-table th, .records-table td {{ border: 1px solid #475569; padding: 6px; vertical-align: middle; word-break: break-word; }}
    .records-table th {{ background: #E2E8F0; text-align: center; font-weight: 700; }}
    .tc {{ text-align: center; }} .tl {{ text-align: left; }}
    .sub-txt {{ font-size: 9.5px; color: #475569; }}
    .empty-cell {{ text-align: center; padding: 20px; color: #059669; font-weight: 700; }}
    .badge {{ display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 9.5px; font-weight: 700; }}
    .badge-red {{ background: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; }}
    .badge-amber {{ background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; }}
    .good-box {{
        background: #ECFDF5; border: 1px solid #6EE7B7; border-radius: 8px;
        padding: 10px 14px; margin-bottom: 14px;
    }}
    .good-box h4 {{ margin: 0 0 6px 0; color: #065F46; font-size: 12px; }}
    .good-box ul {{ margin: 0; padding-left: 18px; }}
    .doc-footer {{
        margin-top: 16px; border-top: 1.5px solid #CBD5E1; padding-top: 10px;
        display: flex; justify-content: space-between; align-items: flex-end;
    }}
    .seal-box {{ display: flex; align-items: center; gap: 10px; }}
    .seal-stamp {{
        width: 17mm; height: 17mm; border: 1.5px dashed #DC2626; border-radius: 4px;
        display: flex; align-items: center; justify-content: center; text-align: center;
        font-size: 9.5px; font-weight: 700; color: #DC2626;
    }}
    @media print {{
        body {{ background: #FFFFFF; padding: 0; }}
        .no-print {{ display: none !important; }}
        .sheet {{ width: 100%; min-height: auto; padding: 0; box-shadow: none; }}
    }}
</style>
</head>
<body>
    <div class="toolbar no-print">
        <div>🛡️ AI 공단 모의감사 진단 보고서 A4 미리보기</div>
        <button class="print-btn" onclick="window.focus(); window.print();">🖨️ 보고서 인쇄 / PDF 저장</button>
    </div>
    <div class="sheet">
        <div class="doc-header">
            <div>
                <div class="doc-subtitle">{_esc(clean_org)} · {_esc(org_type)}</div>
                <h1 class="doc-title">AI 공단 평가·현지조사 사전 모의감사 진단 보고서</h1>
                <div class="sub-txt" style="margin-top:4px;">감사 기간: {_esc(period_label)} | 점검 기록: {total_checked}건 | 분석 엔진: {_esc(engine)}</div>
            </div>
            <table class="approval-table">
                <tr><th rowspan="2" class="appr-label">결<br>재</th><th class="appr-role">담당</th><th class="appr-role">팀장</th><th class="appr-role">시설장</th></tr>
                <tr><td class="appr-sign">(인)</td><td class="appr-sign">(인)</td><td class="appr-sign">(인)</td></tr>
            </table>
        </div>

        <div class="score-banner">
            <div class="score-num">{score}점 <span style="font-size:13px; color:#1E3A5F;">/ 100 ({_esc(grade_label)})</span></div>
            <div class="score-summary">{_esc(summary)}</div>
        </div>

        <table class="records-table">
            <thead>
                <tr>
                    <th style="width:13%;">위험도</th>
                    <th style="width:22%;">점검 항목 / 대상</th>
                    <th style="width:32%;">진단 내용</th>
                    <th style="width:33%;">수정 권장 문안 및 보완 방안</th>
                </tr>
            </thead>
            <tbody>
                {risk_rows_html}
            </tbody>
        </table>

        <div class="good-box">
            <h4>🟢 양호 평가 사항</h4>
            <ul>{good_li}</ul>
        </div>

        <div class="doc-footer">
            <div class="sub-txt">※ 본 보고서는 공단 정기평가 및 현지조사 사전 대비를 위한 내부 품질관리 자료입니다.<br/>※ 출력일시: {_esc(printed_at)}</div>
            <div class="seal-box">
                <strong style="font-size:12px;">{_esc(clean_org)} 시설장</strong>
                <div class="seal-stamp">기관<br/>직인</div>
            </div>
        </div>
    </div>
    <script>{auto_print_js}</script>
</body>
</html>
"""

