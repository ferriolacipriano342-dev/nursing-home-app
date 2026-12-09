"""공단 정기평가 제출용 A4 결재 서식 HTML 생성 모듈."""

from __future__ import annotations

import html
from datetime import date

import pandas as pd

from sheets_client import get_kst_now, parse_bool


def _esc(val: object) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    return html.escape(str(val)).replace("\n", "<br>")


def build_a4_print_html(
    df: pd.DataFrame,
    start_date: date | None,
    end_date: date | None,
    selected_resident: str,
    selected_eval_code: str,
    auto_print: bool = True,
) -> str:
    """필터링된 기록을 A4 공단 평가 서식 HTML 문자열로 생성합니다."""
    printed_at = get_kst_now().strftime("%Y-%m-%d %H:%M")
    if start_date and end_date:
        period_text = f"{start_date.strftime('%Y-%m-%d')} ~ {end_date.strftime('%Y-%m-%d')}"
    else:
        period_text = "전체 기간"

    nursing_cnt = (
        int(df["간호인계_필요"].apply(parse_bool).sum()) if not df.empty else 0
    )
    guardian_cnt = (
        int(df["보호자안내_필요"].apply(parse_bool).sum()) if not df.empty else 0
    )

    rows_html_parts: list[str] = []
    if df.empty:
        rows_html_parts.append(
            """
            <tr>
                <td colspan="8" style="text-align:center; padding: 28px; color: #64748B;">
                    조회된 기록이 없습니다.
                </td>
            </tr>
            """
        )
    else:
        for idx, (_, row) in enumerate(df.iterrows(), start=1):
            note_text = str(row.get("특이사항_공식문체", "")).strip()
            if not note_text:
                note_text = str(row.get("특이사항_음성원문", "")).strip()
            if not note_text:
                note_text = "-"

            badges: list[str] = []
            if parse_bool(row.get("간호인계_필요", False)):
                badges.append('<span class="badge badge-nurse">간호인계</span>')
            if parse_bool(row.get("보호자안내_필요", False)):
                badges.append('<span class="badge badge-guard">보호자안내</span>')
            badge_html = (
                f'<div class="badge-wrap">{"".join(badges)}</div>' if badges else ""
            )

            created_raw = str(row.get("작성일시", "")).strip()
            # "YYYY-MM-DD HH:MM:SS" -> 두 줄 표시로 A4 폭 절약
            if " " in created_raw:
                d_part, t_part = created_raw.split(" ", 1)
                date_display = f"{_esc(d_part)}<br><span class='sub-time'>{_esc(t_part[:5])}</span>"
            else:
                date_display = _esc(created_raw)

            rows_html_parts.append(
                f"""
                <tr>
                    <td class="col-no">{idx}</td>
                    <td class="col-date">{date_display}</td>
                    <td class="col-resident">{_esc(row.get("수급자코드", ""))}<br><span class="sub-time">{_esc(row.get("작성자코드", ""))}</span></td>
                    <td class="col-meal">{_esc(row.get("식사_섭취량", ""))}</td>
                    <td class="col-excr">{_esc(row.get("배설_상태", ""))}</td>
                    <td class="col-note">{_esc(note_text)}{badge_html}</td>
                    <td class="col-eval">{_esc(row.get("평가영역코드", ""))}</td>
                    <td class="col-status">{_esc(row.get("결재상태", ""))}</td>
                </tr>
                """
            )

    rows_html = "\n".join(rows_html_parts)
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
<title>일일 상태변화 및 급여제공 기록지</title>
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
        font-size: 11.5px;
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
        background: #0F766E;
        color: #FFFFFF;
        padding: 10px 16px;
        border-radius: 10px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.12);
    }}

    .toolbar-text {{
        font-size: 13.5px;
        font-weight: 600;
    }}

    .print-btn {{
        background: #FFFFFF;
        color: #0F766E;
        border: none;
        border-radius: 8px;
        padding: 9px 18px;
        font-size: 14px;
        font-weight: 700;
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
        padding: 14mm 12mm;
        box-shadow: 0 4px 18px rgba(15, 23, 42, 0.14);
    }}

    .doc-header {{
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        gap: 12px;
        margin-bottom: 14px;
        border-bottom: 2px solid #111827;
        padding-bottom: 10px;
    }}

    .title-area {{
        flex: 1;
        padding-top: 6px;
    }}

    .doc-subtitle {{
        font-size: 10.5px;
        color: #475569;
        margin-bottom: 4px;
        letter-spacing: 0.4px;
    }}

    .doc-title {{
        font-size: 21px;
        font-weight: 800;
        letter-spacing: 1px;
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
        font-size: 10px;
        color: #94A3B8;
        vertical-align: bottom;
        padding-bottom: 3px;
    }}

    .meta-table {{
        width: 100%;
        border-collapse: collapse;
        margin-bottom: 12px;
        font-size: 11px;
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
        font-size: 10.8px;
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

    .col-no {{ width: 5%; text-align: center; }}
    .col-date {{ width: 13%; text-align: center; }}
    .col-resident {{ width: 12%; text-align: center; font-weight: 600; }}
    .col-meal {{ width: 9%; text-align: center; }}
    .col-excr {{ width: 10%; text-align: center; }}
    .col-note {{ width: 31%; text-align: left; vertical-align: top !important; }}
    .col-eval {{ width: 13%; text-align: center; font-size: 9.8px; }}
    .col-status {{ width: 7%; text-align: center; }}

    .sub-time {{
        font-size: 9.5px;
        color: #475569;
        font-weight: 400;
    }}

    .badge-wrap {{
        margin-top: 4px;
        display: flex;
        flex-wrap: wrap;
        gap: 4px;
    }}

    .badge {{
        display: inline-block;
        padding: 1px 5px;
        border-radius: 3px;
        font-size: 9.5px;
        font-weight: 700;
    }}

    .badge-nurse {{
        background: #FEE2E2;
        color: #991B1B;
        border: 1px solid #FCA5A5;
    }}

    .badge-guard {{
        background: #FEF3C7;
        color: #92400E;
        border: 1px solid #FCD34D;
    }}

    .doc-footer {{
        margin-top: 14px;
        display: flex;
        justify-content: space-between;
        font-size: 10px;
        color: #64748B;
        border-top: 1px solid #CBD5E1;
        padding-top: 6px;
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
            📄 A4 공단 평가 제출용 서식 미리보기 (인쇄 창에서 'PDF로 저장' 선택 가능)
        </div>
        <button class="print-btn" onclick="window.focus(); window.print();">
            🖨️ 인쇄 / PDF 저장
        </button>
    </div>

    <div class="sheet">
        <div class="doc-header">
            <div class="title-area">
                <div class="doc-subtitle">노인요양공동생활가정 장기요양기관 정기평가 기록서식</div>
                <h1 class="doc-title">일일 상태변화 및 급여제공 기록지</h1>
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
                <th>조회 기간</th>
                <td>{_esc(period_text)}</td>
                <th>대상 수급자</th>
                <td>{_esc(selected_resident)}</td>
                <th>평가영역</th>
                <td>{_esc(selected_eval_code)}</td>
            </tr>
            <tr>
                <th>총 기록 건수</th>
                <td><strong>{len(df)}건</strong></td>
                <th>간호인계 / 보호자안내</th>
                <td>간호인계 {nursing_cnt}건 / 보호자안내 {guardian_cnt}건</td>
                <th>출력 일시</th>
                <td>{_esc(printed_at)}</td>
            </tr>
        </table>

        <table class="records-table">
            <thead>
                <tr>
                    <th class="col-no">No</th>
                    <th class="col-date">작성일시</th>
                    <th class="col-resident">수급자<br>(작성자)</th>
                    <th class="col-meal">식사</th>
                    <th class="col-excr">배설</th>
                    <th class="col-note">특이사항 및 케어 내용</th>
                    <th class="col-eval">평가영역코드</th>
                    <th class="col-status">결재</th>
                </tr>
            </thead>
            <tbody>
                {rows_html}
            </tbody>
        </table>

        <div class="doc-footer">
            <span>※ 본 기록지는 장기요양기관 급여제공 및 상태변화 관리 평가 증빙자료로 활용됩니다.</span>
            <span>출력일시: {_esc(printed_at)}</span>
        </div>
    </div>

    <script>
        {auto_print_js}
    </script>
</body>
</html>
"""
