"""Google Sheets 연동 모듈 (gspread + google-auth)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

SPREADSHEET_URL = (
    "https://docs.google.com/spreadsheets/d/"
    "1i495gZ7_66cHQSK_v-ZM-15fdrzfSgH8Hx_3lFhZQVw/edit"
)
SERVICE_ACCOUNT_PATH = Path(__file__).resolve().parent / "service_account.json"

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

SHEET_RESIDENTS = "MASTER_수급자"
SHEET_STAFF = "MASTER_종사자"
SHEET_CARE_LOG = "LOG_일일상태및케어"

RESIDENT_COLUMNS = [
    "수급자코드",
    "상태",
    "등급",
    "입소일",
    "욕구사정_도래일",
    "급여계획_도래일",
    "주의사항_요약",
    "보호자_연락주기",
]

STAFF_COLUMNS = [
    "종사자코드",
    "직종",
    "앱_권한",
    "재직상태",
    "입사일",
    "법정교육_만료일",
    "건강검진_만료일",
]

CARE_LOG_COLUMNS = [
    "기록ID",
    "작성일시",
    "수급자코드",
    "작성자코드",
    "식사_섭취량",
    "배설_상태",
    "특이사항_음성원문",
    "특이사항_공식문체",
    "간호인계_필요",
    "보호자안내_필요",
    "평가영역코드",
    "결재상태",
    "수정사유",
]

KST = ZoneInfo("Asia/Seoul")


class SheetsConnectionError(RuntimeError):
    """구글 시트 연결 또는 권한 오류."""


def _get_secrets_service_account() -> dict[str, Any] | None:
    """Streamlit Cloud의 st.secrets["gcp_service_account"]가 있으면 dict로 반환합니다."""
    try:
        if "gcp_service_account" in st.secrets:
            return dict(st.secrets["gcp_service_account"])
    except Exception:
        return None
    return None


def get_service_account_email() -> str:
    """st.secrets 또는 service_account.json에서 서비스 계정 이메일을 읽어 반환합니다."""
    secrets_info = _get_secrets_service_account()
    if secrets_info:
        return str(secrets_info.get("client_email", "(이메일 확인 불가)"))
    if not SERVICE_ACCOUNT_PATH.exists():
        return "(service_account.json 파일 없음)"
    try:
        data = json.loads(SERVICE_ACCOUNT_PATH.read_text(encoding="utf-8"))
        return str(data.get("client_email", "(이메일 확인 불가)"))
    except Exception:
        return "(이메일 확인 불가)"


def get_kst_now() -> datetime:
    """현재 한국 시간(KST)을 반환합니다."""
    return datetime.now(KST)


def parse_bool(value: Any) -> bool:
    """구글 시트의 다양한 불리언 표현(TRUE/FALSE, Y/N, O/X, 1/0, 체크 등)을 bool로 변환."""
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    text = str(value).strip().upper()
    return text in {"TRUE", "T", "YES", "Y", "1", "O", "○", "예", "필요", "CHECKED"}


@st.cache_resource(show_spinner=False)
def _get_gspread_client() -> gspread.Client:
    # 1순위: Streamlit Cloud Secrets (st.secrets["gcp_service_account"])
    secrets_info = _get_secrets_service_account()
    if secrets_info:
        creds = Credentials.from_service_account_info(secrets_info, scopes=SCOPES)
        return gspread.authorize(creds)

    # 2순위: 로컬 개발 환경 (service_account.json)
    if not SERVICE_ACCOUNT_PATH.exists():
        raise SheetsConnectionError(
            "Google 서비스 계정 인증 정보를 찾을 수 없습니다.\n"
            "- Streamlit Cloud: `st.secrets[\"gcp_service_account\"]`를 등록해 주세요.\n"
            f"- 로컬 환경: `{SERVICE_ACCOUNT_PATH}` 파일이 있는지 확인해 주세요."
        )
    creds = Credentials.from_service_account_file(
        str(SERVICE_ACCOUNT_PATH), scopes=SCOPES
    )
    return gspread.authorize(creds)


def open_spreadsheet() -> gspread.Spreadsheet:
    """연동 대상 구글 스프레드시트를 엽니다."""
    try:
        client = _get_gspread_client()
        return client.open_by_url(SPREADSHEET_URL)
    except PermissionError as exc:
        email = get_service_account_email()
        raise SheetsConnectionError(
            "구글 시트 접근 권한이 없습니다(403).\n\n"
            "구글 시트 우측 상단 **[공유]** 버튼에서 아래 서비스 계정 이메일을 "
            "**편집자(Editor)** 권한으로 추가한 뒤 새로고침해 주세요.\n\n"
            f"- 서비스 계정 이메일: `{email}`"
        ) from exc
    except gspread.exceptions.APIError as exc:
        email = get_service_account_email()
        raise SheetsConnectionError(
            f"구글 시트 API 오류가 발생했습니다: {exc}\n\n"
            f"구글 시트에 `{email}` 계정이 편집자로 공유되어 있는지 확인해 주세요."
        ) from exc
    except Exception as exc:
        raise SheetsConnectionError(f"구글 시트 연결 중 오류가 발생했습니다: {exc}") from exc


def _worksheet_to_df(
    spreadsheet: gspread.Spreadsheet,
    sheet_name: str,
    expected_columns: list[str],
) -> pd.DataFrame:
    """워크시트 데이터를 DataFrame으로 안전하게 로드합니다."""
    try:
        ws = spreadsheet.worksheet(sheet_name)
    except gspread.exceptions.WorksheetNotFound as exc:
        raise SheetsConnectionError(
            f"`{sheet_name}` 시트 탭을 찾을 수 없습니다. 시트 이름을 확인해 주세요."
        ) from exc

    values = ws.get_all_values()
    if not values:
        return pd.DataFrame(columns=expected_columns)

    headers = [str(col).strip() for col in values[0]]
    rows = values[1:]

    # 완전히 비어 있는 행 제거
    non_empty_rows = [
        row for row in rows if any(str(cell).strip() != "" for cell in row)
    ]

    if not non_empty_rows:
        df = pd.DataFrame(columns=headers)
    else:
        # 행 길이를 헤더 길이에 맞춰 보정
        normalized_rows = []
        col_len = len(headers)
        for row in non_empty_rows:
            if len(row) < col_len:
                row = row + [""] * (col_len - len(row))
            elif len(row) > col_len:
                row = row[:col_len]
            normalized_rows.append([str(cell).strip() for cell in row])
        df = pd.DataFrame(normalized_rows, columns=headers)

    for col in expected_columns:
        if col not in df.columns:
            df[col] = ""

    return df


@st.cache_data(ttl=60, show_spinner=False)
def load_residents() -> pd.DataFrame:
    """MASTER_수급자 시트를 로드합니다."""
    sh = open_spreadsheet()
    return _worksheet_to_df(sh, SHEET_RESIDENTS, RESIDENT_COLUMNS)


@st.cache_data(ttl=60, show_spinner=False)
def load_staff() -> pd.DataFrame:
    """MASTER_종사자 시트를 로드합니다."""
    sh = open_spreadsheet()
    return _worksheet_to_df(sh, SHEET_STAFF, STAFF_COLUMNS)


@st.cache_data(ttl=30, show_spinner=False)
def load_care_logs() -> pd.DataFrame:
    """LOG_일일상태및케어 시트를 로드합니다."""
    sh = open_spreadsheet()
    df = _worksheet_to_df(sh, SHEET_CARE_LOG, CARE_LOG_COLUMNS)
    # 체크박스(FALSE)만 미리 채워진 빈 서식 행 제거
    if not df.empty:
        has_content = (
            (df["기록ID"].astype(str).str.strip() != "")
            | (df["작성일시"].astype(str).str.strip() != "")
            | (df["수급자코드"].astype(str).str.strip() != "")
        )
        df = df[has_content].reset_index(drop=True)

    if not df.empty:
        df["간호인계_필요_bool"] = df["간호인계_필요"].apply(parse_bool)
        df["보호자안내_필요_bool"] = df["보호자안내_필요"].apply(parse_bool)
        df["작성일자"] = pd.to_datetime(
            df["작성일시"], errors="coerce"
        ).dt.date
    else:
        df["간호인계_필요_bool"] = pd.Series(dtype=bool)
        df["보호자안내_필요_bool"] = pd.Series(dtype=bool)
        df["작성일자"] = pd.Series(dtype=object)
    return df


def clear_all_caches() -> None:
    """시트 조회 캐시를 모두 초기화합니다."""
    load_residents.clear()
    load_staff.clear()
    load_care_logs.clear()


def append_care_log(
    resident_code: str,
    staff_code: str,
    meal_intake: str,
    excretion_status: str,
    raw_note: str,
    need_nursing_handoff: bool,
    need_guardian_notice: bool,
) -> dict[str, Any]:
    """LOG_일일상태및케어 시트 맨 아래 행에 새 기록을 추가합니다."""
    now = get_kst_now()
    record_id = f"CARE_{now.strftime('%Y%m%d_%H%M%S')}"
    created_at = now.strftime("%Y-%m-%d %H:%M:%S")
    cleaned_note = raw_note.strip()
    eval_code = (
        "E4_급여제공, E3_수급자권리"
        if need_guardian_notice
        else "E4_급여제공"
    )

    record: dict[str, Any] = {
        "기록ID": record_id,
        "작성일시": created_at,
        "수급자코드": resident_code,
        "작성자코드": staff_code,
        "식사_섭취량": meal_intake,
        "배설_상태": excretion_status,
        "특이사항_음성원문": cleaned_note,
        "특이사항_공식문체": cleaned_note,  # 추후 AI 보정 연동 예정
        "간호인계_필요": need_nursing_handoff,
        "보호자안내_필요": need_guardian_notice,
        "평가영역코드": eval_code,
        "결재상태": "대기",
        "수정사유": "",
    }

    sh = open_spreadsheet()
    try:
        ws = sh.worksheet(SHEET_CARE_LOG)
    except gspread.exceptions.WorksheetNotFound as exc:
        raise SheetsConnectionError(
            f"`{SHEET_CARE_LOG}` 시트 탭을 찾을 수 없습니다."
        ) from exc

    # 실제 시트의 1행 헤더 순서에 맞춰 컬럼 정렬 (헤더가 비어있으면 기본 순서 사용)
    existing_headers = [str(c).strip() for c in ws.row_values(1)]
    if existing_headers:
        row_values = [record.get(col, "") for col in existing_headers]
    else:
        ws.append_row(CARE_LOG_COLUMNS, value_input_option="USER_ENTERED")
        row_values = [record.get(col, "") for col in CARE_LOG_COLUMNS]

    # 체크박스(FALSE)만 채워진 빈 행이 있는 경우, 첫 번째 빈 기록ID 행에 바로 기입
    col_a = ws.col_values(1)
    next_row = len(col_a) + 1
    for idx in range(2, len(col_a) + 1):
        if str(col_a[idx - 1]).strip() == "":
            next_row = idx
            break

    if next_row <= ws.row_count:
        ws.update(
            range_name=f"A{next_row}",
            values=[row_values],
            value_input_option="USER_ENTERED",
        )
    else:
        ws.append_row(row_values, value_input_option="USER_ENTERED")

    load_care_logs.clear()
    return record
