"""Google Sheets 6개 탭 통합 연동 및 사진 저장 모듈."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials
from PIL import Image, ImageOps

# 1순위: 요청된 기본 시트 URL, 2순위: 서비스 계정에 공유 확인된 시트 URL
PRIMARY_SPREADSHEET_URL = (
    "https://docs.google.com/spreadsheets/d/"
    "11tBL3yHyQNLb0A32Saiv1TpjIwzpasZEjIpuc6FgOB4/edit?gid=917599794#gid=917599794"
)
FALLBACK_SPREADSHEET_URL = (
    "https://docs.google.com/spreadsheets/d/"
    "1i495gZ7_66cHQSK_v-ZM-15fdrzfSgH8Hx_3lFhZQVw/edit"
)

BASE_DIR = Path(__file__).resolve().parent
SERVICE_ACCOUNT_PATH = BASE_DIR / "service_account.json"
UPLOADED_PHOTOS_DIR = BASE_DIR / "uploaded_photos"

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

SHEET_RESIDENTS = "MASTER_수급자"
SHEET_STAFF = "MASTER_종사자"
SHEET_CARE_LOG = "LOG_일일상태및케어"
SHEET_PROGRAM_LOG = "LOG_프로그램일지"
SHEET_SAFETY_LOG = "LOG_환경안전소독"
SHEET_MEETING_LOG = "LOG_회의및교육"

LOG_SHEET_META: dict[str, dict[str, Any]] = {
    SHEET_CARE_LOG: {
        "label": "일일상태 및 케어",
        "short": "일일케어",
        "icon": "🩺",
        "prefix": "CARE",
        "date_col": "작성일시",
        "photo_col": None,
        "default_eval": "E4_급여제공",
        "doc_title": "일일 상태변화 및 급여제공 기록지",
        "doc_subtitle": "노인요양공동생활가정 장기요양기관 정기평가 기록서식 (급여제공)",
    },
    SHEET_PROGRAM_LOG: {
        "label": "프로그램 일지",
        "short": "프로그램",
        "icon": "🎨",
        "prefix": "PRG",
        "date_col": "진행일자",
        "photo_col": "증빙사진_URL",
        "default_eval": "E4_급여제공",
        "doc_title": "인지·여가 프로그램 운영일지",
        "doc_subtitle": "노인요양공동생활가정 장기요양기관 정기평가 기록서식 (프로그램 운영)",
    },
    SHEET_SAFETY_LOG: {
        "label": "환경안전·소독 일지",
        "short": "환경안전",
        "icon": "🛡️",
        "prefix": "SAFE",
        "date_col": "점검일자",
        "photo_col": "증빙사진_URL",
        "default_eval": "E2_환경안전",
        "doc_title": "시설 환경안전 및 방역·소독 일지",
        "doc_subtitle": "노인요양공동생활가정 장기요양기관 정기평가 기록서식 (환경 및 안전)",
    },
    SHEET_MEETING_LOG: {
        "label": "회의 및 교육 일지",
        "short": "회의·교육",
        "icon": "📚",
        "prefix": "EDU",
        "date_col": "실시일자",
        "photo_col": "증빙자료_URL",
        "default_eval": "E1_기관운영",
        "doc_title": "직원 회의 및 법정교육 일지",
        "doc_subtitle": "노인요양공동생활가정 장기요양기관 정기평가 기록서식 (기관운영)",
    },
}

DEFAULT_COLUMNS: dict[str, list[str]] = {
    SHEET_RESIDENTS: [
        "수급자코드",
        "상태",
        "등급",
        "입소일",
        "욕구사정_도래일",
        "급여계획_도래일",
        "주의사항_요약",
        "보호자_연락주기",
    ],
    SHEET_STAFF: [
        "종사자코드",
        "직종",
        "앱_권한",
        "재직상태",
        "입사일",
        "법정교육_만료일",
        "건강검진_만료일",
    ],
    SHEET_CARE_LOG: [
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
    ],
    SHEET_PROGRAM_LOG: [
        "기록ID",
        "진행일자",
        "프로그램명",
        "영역구분",
        "진행자코드",
        "참여_수급자목록",
        "진행내용_및_반응",
        "증빙사진_URL",
        "평가영역코드",
        "결재상태",
    ],
    SHEET_SAFETY_LOG: [
        "기록ID",
        "점검일자",
        "점검유형",
        "점검자코드",
        "점검항목_결과",
        "이상유무",
        "조치내용",
        "증빙사진_URL",
        "평가영역코드",
        "결재상태",
    ],
    SHEET_MEETING_LOG: [
        "기록ID",
        "실시일자",
        "구분",
        "제목_안건",
        "강사_주관자",
        "참석자_코드목록",
        "주요내용_결정사항",
        "증빙자료_URL",
        "평가영역코드",
        "결재상태",
    ],
}

KST = ZoneInfo("Asia/Seoul")


class SheetsConnectionError(RuntimeError):
    """구글 시트 연결 또는 권한 오류."""


def get_kst_now() -> datetime:
    """현재 한국 시간(KST)을 반환합니다."""
    return datetime.now(KST)


def parse_bool(value: Any) -> bool:
    """구글 시트의 불리언 표현을 bool로 안전 변환합니다."""
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    text = str(value).strip().upper()
    return text in {"TRUE", "T", "YES", "Y", "1", "O", "○", "예", "필요", "CHECKED"}


def _get_secrets_service_account() -> dict[str, Any] | None:
    """Streamlit Cloud의 st.secrets['gcp_service_account']를 dict로 반환합니다."""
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


@st.cache_resource(show_spinner=False)
def _get_gspread_client() -> gspread.Client:
    # 1순위: Streamlit Cloud Secrets
    secrets_info = _get_secrets_service_account()
    if secrets_info:
        creds = Credentials.from_service_account_info(secrets_info, scopes=SCOPES)
        return gspread.authorize(creds)

    # 2순위: 로컬 service_account.json
    if not SERVICE_ACCOUNT_PATH.exists():
        raise SheetsConnectionError(
            "Google 서비스 계정 인증 정보를 찾을 수 없습니다.\n"
            '- Streamlit Cloud: `st.secrets["gcp_service_account"]`를 등록해 주세요.\n'
            f"- 로컬 환경: `{SERVICE_ACCOUNT_PATH}` 파일이 있는지 확인해 주세요."
        )
    creds = Credentials.from_service_account_file(
        str(SERVICE_ACCOUNT_PATH), scopes=SCOPES
    )
    return gspread.authorize(creds)


def open_spreadsheet() -> gspread.Spreadsheet:
    """연동 대상 구글 스프레드시트를 엽니다 (기본 URL 실패 시 공유 확인 URL 자동 폴백)."""
    client = _get_gspread_client()
    urls_to_try = [PRIMARY_SPREADSHEET_URL, FALLBACK_SPREADSHEET_URL]
    last_exc: Exception | None = None

    for url in urls_to_try:
        try:
            return client.open_by_url(url)
        except (PermissionError, gspread.exceptions.APIError) as exc:
            last_exc = exc
            continue
        except Exception as exc:
            raise SheetsConnectionError(f"구글 시트 연결 중 오류가 발생했습니다: {exc}") from exc

    email = get_service_account_email()
    raise SheetsConnectionError(
        "구글 시트 접근 권한이 없습니다(403).\n\n"
        "구글 시트 우측 상단 **[공유]** 버튼에서 아래 서비스 계정 이메일을 "
        "**편집자(Editor)** 권한으로 추가한 뒤 새로고침해 주세요.\n\n"
        f"- 서비스 계정 이메일: `{email}`\n"
        f"- 상세 오류: `{last_exc}`"
    ) from last_exc


def _col_index_to_letter(col_idx: int) -> str:
    """1-based 컬럼 번호를 A1 표기 열 문자(A, B, ..., AA)로 변환합니다."""
    result = ""
    while col_idx > 0:
        col_idx, rem = divmod(col_idx - 1, 26)
        result = chr(65 + rem) + result
    return result


def _worksheet_to_df(
    spreadsheet: gspread.Spreadsheet,
    sheet_name: str,
    fallback_columns: list[str],
) -> tuple[pd.DataFrame, list[str]]:
    """워크시트 1행(실제 헤더)을 읽어 DataFrame과 헤더 리스트를 안전하게 반환합니다."""
    try:
        ws = spreadsheet.worksheet(sheet_name)
    except gspread.exceptions.WorksheetNotFound as exc:
        raise SheetsConnectionError(
            f"`{sheet_name}` 시트 탭을 찾을 수 없습니다. 시트 탭 이름을 확인해 주세요."
        ) from exc

    values = ws.get_all_values()
    if not values:
        return pd.DataFrame(columns=fallback_columns), list(fallback_columns)

    raw_headers = [str(col).strip() for col in values[0]]
    # 끝부분 빈 헤더 컬럼 제거
    while raw_headers and raw_headers[-1] == "":
        raw_headers.pop()
    headers = raw_headers if raw_headers else list(fallback_columns)

    rows = values[1:]
    col_len = len(headers)
    normalized_rows: list[list[str]] = []
    for row in rows:
        trimmed = row[:col_len]
        if len(trimmed) < col_len:
            trimmed = trimmed + [""] * (col_len - len(trimmed))
        if any(str(cell).strip() != "" for cell in trimmed):
            normalized_rows.append([str(cell).strip() for cell in trimmed])

    if not normalized_rows:
        df = pd.DataFrame(columns=headers)
    else:
        df = pd.DataFrame(normalized_rows, columns=headers)

    # 방어 코드: 기대 컬럼이 시트에 누락되어도 앱 오류가 나지 않도록 빈 컬럼 보정
    for col in fallback_columns:
        if col not in df.columns:
            df[col] = ""

    return df, headers


@st.cache_data(ttl=60, show_spinner=False)
def get_sheet_headers(sheet_name: str) -> list[str]:
    """특정 시트의 실제 1행 헤더 목록을 반환합니다."""
    sh = open_spreadsheet()
    try:
        ws = sh.worksheet(sheet_name)
        headers = [str(c).strip() for c in ws.row_values(1)]
        while headers and headers[-1] == "":
            headers.pop()
        if headers:
            return headers
    except Exception:
        pass
    return list(DEFAULT_COLUMNS.get(sheet_name, []))


@st.cache_data(ttl=60, show_spinner=False)
def load_residents() -> pd.DataFrame:
    """MASTER_수급자 시트를 로드합니다."""
    sh = open_spreadsheet()
    df, _ = _worksheet_to_df(sh, SHEET_RESIDENTS, DEFAULT_COLUMNS[SHEET_RESIDENTS])
    if not df.empty:
        df = df[df["수급자코드"].astype(str).str.strip() != ""].reset_index(drop=True)
    return df


@st.cache_data(ttl=60, show_spinner=False)
def load_staff() -> pd.DataFrame:
    """MASTER_종사자 시트를 로드합니다."""
    sh = open_spreadsheet()
    df, _ = _worksheet_to_df(sh, SHEET_STAFF, DEFAULT_COLUMNS[SHEET_STAFF])
    if not df.empty:
        df = df[df["종사자코드"].astype(str).str.strip() != ""].reset_index(drop=True)
    return df


@st.cache_data(ttl=30, show_spinner=False)
def load_log_sheet(sheet_name: str) -> pd.DataFrame:
    """4종 LOG 시트를 실제 헤더 기준으로 안전하게 로드합니다."""
    sh = open_spreadsheet()
    fallback_cols = DEFAULT_COLUMNS.get(sheet_name, [])
    df, _ = _worksheet_to_df(sh, sheet_name, fallback_cols)

    meta = LOG_SHEET_META.get(sheet_name, {})
    date_col = meta.get("date_col", "작성일시")

    # 체크박스(FALSE)만 채워진 빈 서식 행 제거
    if not df.empty:
        id_non_empty = (
            df["기록ID"].astype(str).str.strip() != ""
            if "기록ID" in df.columns
            else pd.Series(False, index=df.index)
        )
        date_non_empty = (
            df[date_col].astype(str).str.strip() != ""
            if date_col in df.columns
            else pd.Series(False, index=df.index)
        )
        df = df[id_non_empty | date_non_empty].reset_index(drop=True)

    # 날짜 파싱 보조 컬럼
    if not df.empty and date_col in df.columns:
        df["_기준일자"] = pd.to_datetime(df[date_col], errors="coerce").dt.date
    else:
        df["_기준일자"] = pd.Series(dtype=object)

    if sheet_name == SHEET_CARE_LOG:
        if not df.empty:
            df["간호인계_필요_bool"] = df["간호인계_필요"].apply(parse_bool)
            df["보호자안내_필요_bool"] = df["보호자안내_필요"].apply(parse_bool)
        else:
            df["간호인계_필요_bool"] = pd.Series(dtype=bool)
            df["보호자안내_필요_bool"] = pd.Series(dtype=bool)

    return df


def clear_all_caches() -> None:
    """모든 시트 조회 캐시를 초기화합니다."""
    get_sheet_headers.clear()
    load_residents.clear()
    load_staff.clear()
    load_log_sheet.clear()


def generate_record_id(sheet_name: str) -> str:
    """시트 유형에 맞는 고유 기록ID(예: CARE_20261209_164501)를 생성합니다."""
    prefix = LOG_SHEET_META.get(sheet_name, {}).get("prefix", "LOG")
    now = get_kst_now()
    return f"{prefix}_{now.strftime('%Y%m%d_%H%M%S')}"


def save_uploaded_photo(uploaded_file: Any, record_id: str, index: int = 1) -> str:
    """촬영/업로드된 사진을 uploaded_photos/에 압축 저장하고 상대 경로를 반환합니다."""
    UPLOADED_PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", record_id)
    filename = f"{safe_id}_{index:02d}.jpg"
    dest_path = UPLOADED_PHOTOS_DIR / filename

    uploaded_file.seek(0)
    with Image.open(uploaded_file) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        # A4 인쇄 및 용량 최적화를 위해 최대 1280px로 리사이즈
        img.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
        img.save(dest_path, format="JPEG", quality=82, optimize=True)

    return f"uploaded_photos/{filename}"


def find_photos_for_record(record_id: str, photo_field_value: str = "") -> list[Path]:
    """기록ID 또는 시트 사진 경로 필드에서 실제 존재하는 로컬 이미지 파일 목록을 찾습니다."""
    found: list[Path] = []
    seen: set[Path] = set()

    # 1) 시트의 증빙사진_URL / 증빙자료_URL에 기록된 경로 확인
    if photo_field_value:
        for token in re.split(r"[,;\n]+", str(photo_field_value)):
            cleaned = token.strip()
            if not cleaned:
                continue
            candidate = Path(cleaned)
            if not candidate.is_absolute():
                candidate = BASE_DIR / cleaned
            if candidate.exists() and candidate.is_file():
                resolved = candidate.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(resolved)

    # 2) uploaded_photos/{기록ID}* 패턴 매칭 (증빙사진 컬럼이 없는 일일케어 포함)
    if record_id and UPLOADED_PHOTOS_DIR.exists():
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", str(record_id).strip())
        if safe_id:
            for path in sorted(UPLOADED_PHOTOS_DIR.glob(f"{safe_id}*")):
                if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                    resolved = path.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        found.append(resolved)

    return found


def append_log_record(
    sheet_name: str,
    record: dict[str, Any],
    extra_fields: dict[str, str] | None = None,
) -> dict[str, Any]:
    """시트 1행(실제 헤더)과 100% 일치하도록 매핑해 첫 번째 빈 기록 행에 안전하게 저장합니다.

    기관 유형별 특화 항목(extra_fields)은 시트에 해당 컬럼이 있으면 그 컬럼에 저장하고,
    컬럼이 아직 없으면 기존 특이사항/내용 컬럼에 손실 없이 함께 기록합니다.
    """
    sh = open_spreadsheet()
    try:
        ws = sh.worksheet(sheet_name)
    except gspread.exceptions.WorksheetNotFound as exc:
        raise SheetsConnectionError(
            f"`{sheet_name}` 시트 탭을 찾을 수 없습니다."
        ) from exc

    existing_headers = [str(c).strip() for c in ws.row_values(1)]
    while existing_headers and existing_headers[-1] == "":
        existing_headers.pop()

    if not existing_headers:
        fallback_headers = DEFAULT_COLUMNS.get(sheet_name, list(record.keys()))
        ws.append_row(fallback_headers, value_input_option="USER_ENTERED")
        existing_headers = fallback_headers

    merged_record = dict(record)
    unmapped_notes: list[str] = []
    if extra_fields:
        for k, v in extra_fields.items():
            val_str = str(v).strip() if v is not None else ""
            if not val_str:
                continue
            if k in existing_headers:
                merged_record[k] = val_str
            else:
                unmapped_notes.append(f"{k}: {val_str}")

    if unmapped_notes:
        summary_prefix = "[" + " | ".join(unmapped_notes) + "]"
        for note_col in ("특이사항_공식문체", "특이사항_음성원문", "진행내용_및_반응", "점검항목_결과", "주요내용_결정사항"):
            if note_col in existing_headers:
                cur_val = str(merged_record.get(note_col, "")).strip()
                if summary_prefix not in cur_val:
                    merged_record[note_col] = f"{summary_prefix} {cur_val}".strip() if cur_val else summary_prefix
                # 일일케어는 공식문체와 원문 둘 다 비어있지 않게 유지
                if note_col == "특이사항_공식문체":
                    break

    # 실제 시트 헤더와 100% 일치하는 값만 순서대로 매핑 (없는 컬럼 방어)
    row_values: list[Any] = []
    for col in existing_headers:
        val = merged_record.get(col, "")
        if val is None:
            val = ""
        row_values.append(val)

    # 체크박스(FALSE)만 채워진 빈 행을 피하고 첫 번째 빈 기록ID(A열) 행에 기록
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

    load_log_sheet.clear()
    return merged_record


def approve_log_records(
    sheet_name: str,
    record_ids: list[str],
    new_status: str = "승인",
) -> int:
    """선택한 기록ID들의 결재상태를 구글 시트에서 즉시 업데이트합니다."""
    if not record_ids:
        return 0

    target_set = {str(rid).strip() for rid in record_ids if str(rid).strip()}
    if not target_set:
        return 0

    sh = open_spreadsheet()
    try:
        ws = sh.worksheet(sheet_name)
    except gspread.exceptions.WorksheetNotFound as exc:
        raise SheetsConnectionError(
            f"`{sheet_name}` 시트 탭을 찾을 수 없습니다."
        ) from exc

    headers = [str(c).strip() for c in ws.row_values(1)]
    if "기록ID" not in headers or "결재상태" not in headers:
        raise SheetsConnectionError(
            f"`{sheet_name}` 시트에 `기록ID` 또는 `결재상태` 컬럼이 없어 결재 처리를 진행할 수 없습니다."
        )

    id_col_idx = headers.index("기록ID") + 1
    status_col_idx = headers.index("결재상태") + 1
    status_col_letter = _col_index_to_letter(status_col_idx)

    id_values = ws.col_values(id_col_idx)
    batch_updates: list[dict[str, Any]] = []
    for row_idx, cell_val in enumerate(id_values, start=1):
        if row_idx == 1:
            continue
        if str(cell_val).strip() in target_set:
            batch_updates.append(
                {
                    "range": f"{status_col_letter}{row_idx}",
                    "values": [[new_status]],
                }
            )

    if batch_updates:
        ws.batch_update(batch_updates, value_input_option="USER_ENTERED")
        load_log_sheet.clear()

    return len(batch_updates)
