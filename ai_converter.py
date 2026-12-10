"""Gemini 2.5 Flash (google-genai) 기반 노인요양기관 초격차 5대 AI 엔진 + 안전 Fallback 모듈."""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from typing import Any

import pandas as pd
import streamlit as st

try:
    from google import genai
    from google.genai import types as genai_types
except Exception:
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]

GEMINI_MODEL = "gemini-2.5-flash"

VISION_PURPOSES: list[str] = [
    "자동 판별",
    "식사 섭취량 판독",
    "처방전·약봉투 OCR 추출",
    "피부·욕창·안전점검 판독",
    "프로그램 활동 요약",
]


def get_gemini_api_key_and_source() -> tuple[str | None, str]:
    """API 키 우선순위: ① st.secrets -> ② 환경변수 -> ③ 시설장 사이드바 임시 입력."""
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY")
        if secret_key and str(secret_key).strip():
            return str(secret_key).strip(), "Streamlit Secrets"
    except Exception:
        pass

    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key, "환경변수"

    try:
        runtime_key = str(st.session_state.get("runtime_gemini_api_key", "")).strip()
        if runtime_key:
            return runtime_key, "시설장 임시 설정"
    except Exception:
        pass

    return None, "미설정"


def is_gemini_connected() -> tuple[bool, str]:
    """Gemini SDK 및 API 키 연결 가능 여부를 반환합니다."""
    api_key, source = get_gemini_api_key_and_source()
    if api_key and genai is not None:
        return True, source
    return False, source


def _get_genai_client(api_key: str) -> Any:
    if genai is None:
        raise RuntimeError("google-genai 패키지가 설치되어 있지 않습니다.")
    return genai.Client(api_key=api_key)


def _extract_json_block(text: str) -> dict[str, Any] | None:
    """모델 응답 문자열에서 JSON 객체 블록을 안전하게 추출합니다."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    return None


# ==============================================================================
# 1. 공단 정기평가 공식 문체 변환 엔진
# ==============================================================================
def _fallback_formal_convert(
    raw_text: str,
    log_type: str,
    context: dict[str, Any] | None = None,
    facility_profile: dict[str, Any] | None = None,
) -> str:
    text = re.sub(r"\s+", " ", raw_text.strip())
    if not text:
        return ""

    replacements: list[tuple[str, str]] = [
        (r"아침\s*밥|아침\s*식사", "조식"),
        (r"점심\s*밥|점심\s*식사", "중식"),
        (r"저녁\s*밥|저녁\s*식사", "석식"),
        (r"밥을?\s*잘\s*드셨고|식사\s*잘\s*하셨고|잘\s*드셨고", "식사를 원활히 섭취하였으며"),
        (r"밥을?\s*잘\s*드셨|식사\s*잘\s*하셨|잘\s*드심|잘\s*먹음", "식사를 원활히 섭취함"),
        (r"안\s*드심|거부하심|안\s*먹음", "식사 섭취를 거부함"),
        (r"조금만\s*드심|조금\s*드셨", "식사 섭취량이 다소 저조함"),
        (r"컨디션\s*좋아\s*보이심|컨디션\s*좋음|기분\s*좋으심", "전반적인 컨디션 및 정서 상태 양호함"),
        (r"기침을?\s*두\s*번\s*하셨는데", "간헐적 기침(2회) 증상이 관찰되었으나"),
        (r"기침을?\s*두\s*번\s*하셨", "간헐적 기침(2회) 증상이 관찰됨"),
        (r"기침을?\s*하심|기침\s*하심|기침함", "기침 증상이 관찰됨"),
        (r"열은?\s*없음|열\s*없으심|열이?\s*안\s*남", "발열 증상은 관찰되지 않음"),
        (r"열이?\s*남|열\s*있으심|열\s*있음", "미열/발열 증상이 관찰되어 활력징후를 확인함"),
        (r"물\s*많이\s*드림|수분\s*섭취\s*도와드림", "충분한 수분 섭취를 지원함"),
        (r"기저귀\s*갈아드림|기저귀\s*교체함", "위생 관리를 위해 기저귀 교체를 실시함"),
        (r"천천히\s*걸으심|걸음이\s*느리심", "보행 속도 저하가 관찰되어 낙상 예방을 위해 근접 부축 지원함"),
        (r"넘어질\s*뻔\s*하심|비틀거리심", "보행 불안정이 관찰되어 즉시 안전 부축 및 낙상 예방 조치함"),
        (r"산책\s*하심|산책함", "안전하게 실내외 보행 및 산책 활동을 지원함"),
        (r"잘\s*주무심|푹\s*주무심", "안정적인 수면 상태를 유지함"),
        (r"못\s*주무심|잠을?\s*설치심", "야간 수면 불안정이 관찰되어 정서적 안정을 지원함"),
        (r"차\s*잘\s*타고\s*오심|안전하게\s*등원함", "송영 차량 승·하차 안전을 확인하며 안전하게 등원 지원함"),
        (r"집\s*청소\s*도와드림|방\s*청소함", "주거 환경 청결 유지를 위한 일상생활 지원을 실시함"),
        (r"목욕\s*시켜드림|목욕\s*함", "신체 청결 유지 및 피부 상태 확인을 병행하여 목욕 급여를 제공함"),
        (r"즐겁게\s*참여하심|재밌게\s*하심|잘\s*참여하심", "긍정적인 반응을 보이며 프로그램에 적극 참여함"),
        (r"청소\s*깨끗이\s*함|청소함", "시설 내 청결 및 위생 환경 정비를 실시함"),
        (r"소독함|방역함", "감염 예방을 위한 방역 및 소독 조치를 완료함"),
        (r"이상\s*없음|문제\s*없음|괜찮음", "점검 결과 특이 이상 사항 없음 확인함"),
        (r"교육\s*받음|교육\s*함", "종사자 대상 직무·법정 교육을 실시함"),
        (r"회의\s*함|논의\s*함", "안건에 대해 종사자 간 협의를 진행함"),
    ]

    converted = text
    for pattern, repl in replacements:
        converted = re.sub(pattern, repl, converted)

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", converted) if s.strip()]
    formal_sentences: list[str] = []
    for sent in sentences:
        s = sent.rstrip(".")
        s = re.sub(r"하셨습니다$|했어요$|했음$|하심$", "함", s)
        s = re.sub(r"보이셨습니다$|보였어요$|보이심$", "관찰됨", s)
        s = re.sub(r"있었습니다$|있어요$|있으심$", "확인됨", s)
        s = re.sub(r"없었습니다$|없어요$|없으심$", "없음", s)
        s = re.sub(r"드렸습니다$|드렸어요$|드림$", "지원함", s)
        s = re.sub(r"습니다$|입니다$|해요$|에요$|예요$", "함", s)
        if not s.endswith(("함", "됨", "음", "임", "요", "다")):
            s = s + " 확인함"
        formal_sentences.append(s + ".")

    result = " ".join(formal_sentences)

    if context and ("일일" in log_type or "급여제공" in log_type):
        extras: list[str] = []
        mode = facility_profile.get("mode") if facility_profile else "residential"
        if mode == "day_care" and context.get("송영_안전확인"):
            extras.append("송영 차량 승·하차 및 안전벨트 착용 상태를 확인함.")
        elif mode == "home_visit" and context.get("방문_급여종류"):
            extras.append(f"{context['방문_급여종류']} 급여제공 계획에 따라 맞춤형 재가 서비스를 지원함.")
        if context.get("간호인계_필요"):
            extras.append("상태 확인을 위해 간호 파트에 인계 요청함.")
        if context.get("보호자안내_필요"):
            extras.append("수급자 상태 변화에 대해 보호자 안내 예정임.")
        for ex in extras:
            if ex not in result:
                result = f"{result} {ex}".strip()

    return result


def convert_to_official_style(
    raw_text: str,
    log_type: str = "일일상태 및 케어",
    context: dict[str, Any] | None = None,
    facility_profile: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """구어체 원문을 Gemini 2.5 Flash로 공단 평가용 공식 문체로 변환합니다."""
    if not raw_text or not raw_text.strip():
        return "", "입력 내용 없음"

    api_key, _ = get_gemini_api_key_and_source()
    if api_key and genai is not None:
        try:
            ctx_lines = [f"- {k}: {v}" for k, v in (context or {}).items() if v]
            ctx_block = "\n".join(ctx_lines) if ctx_lines else "없음"
            org_type = facility_profile.get("short_name", "장기요양기관") if facility_profile else "장기요양기관"
            benefit_type = facility_profile.get("benefit_type", "장기요양급여") if facility_profile else "장기요양급여"

            prompt = (
                f"당신은 대한민국 {org_type}({benefit_type}) 국민건강보험공단 정기평가 전문 사회복지사·간호사입니다.\n"
                f"아래 현장 직원의 구어체 메모를 '{org_type} - {log_type}' 공단 정기평가 만점 기준의 객관적이고 전문적인 "
                "공식 기록 문체(~함, ~관찰됨, ~지원함, ~조치함 등 보고체)로 다듬어 주세요.\n"
                "규칙:\n"
                "1. 원문에 없는 사실(수치, 약물, 진단 등)은 절대 지어내지 마세요.\n"
                "2. 간결하고 명확하게 2~4문장 이내로 작성하세요.\n"
                "3. 마크다운 기호나 설명 없이 변환된 공식 기록 문장만 출력하세요.\n\n"
                f"[참고 정보]\n{ctx_block}\n\n"
                f"[현장 원문]\n{raw_text.strip()}"
            )
            client = _get_genai_client(api_key)
            resp = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
            )
            text = (getattr(resp, "text", None) or "").strip()
            if text:
                return text, f"Gemini 2.5 Flash ({benefit_type})"
        except Exception:
            pass

    converted = _fallback_formal_convert(raw_text, log_type, context, facility_profile)
    benefit_tag = facility_profile.get("benefit_type", "표준") if facility_profile else "표준"
    return converted, f"요양 실무 표준 문체 엔진 ({benefit_tag})"


# ==============================================================================
# 2. 멀티모달 AI 사진·문서 자동 판독 (Gemini 2.5 Flash Vision)
# ==============================================================================
def analyze_field_photo(
    image_bytes: bytes,
    mime_type: str,
    purpose: str = "자동 판별",
    log_type: str = "일일상태 및 케어",
    facility_profile: dict[str, Any] | None = None,
) -> tuple[str, str, str]:
    """첨부된 현장 사진을 Gemini Vision으로 판독해 (현장원문, 공식문체, 엔진명)을 반환합니다."""
    org_type = facility_profile.get("short_name", "장기요양기관") if facility_profile else "장기요양기관"
    api_key, _ = get_gemini_api_key_and_source()

    purpose_guide = {
        "자동 판별": "사진의 내용(식판/식사, 약봉투·처방전, 피부·욕창, 시설 안전·소독 현장, 프로그램 활동 등)을 스스로 파악하여 요양 기록에 필요한 핵심 사실을 추출하세요.",
        "식사 섭취량 판독": "식판의 음식 구성과 잔반 상태를 보고 섭취량(전량/1/2이상/1/2미만/거부 추정)과 특이사항을 객관적으로 기록하세요.",
        "처방전·약봉투 OCR 추출": "처방전·약봉투의 글자를 정확히 판독(OCR)하여 병원명, 처방일, 주요 약품명·복용법(식후 30분 등)을 투약 관리 기록으로 정리하세요.",
        "피부·욕창·안전점검 판독": "피부 발적·부종·상처 여부 또는 시설 안전·소독 점검 항목(소화기, 난간, 청결 상태 등)을 객관적으로 관찰 기록하세요(의료 진단 단정 금지, 관찰 소견 중심).",
        "프로그램 활동 요약": "어르신들의 활동 내용, 참여 분위기, 인지·신체 자극 요소와 긍정적 반응을 프로그램 운영일지 형식으로 요약하세요.",
    }.get(purpose, "사진의 핵심 내용을 객관적으로 정리하세요.")

    if api_key and genai is not None and genai_types is not None:
        try:
            prompt = (
                f"당신은 대한민국 {org_type}의 장기요양 정기평가 전문 기록사입니다.\n"
                f"[일지 유형]: {log_type}\n"
                f"[판독 용도]: {purpose} — {purpose_guide}\n\n"
                "아래 JSON 형식으로만 정확히 응답하세요(마크다운 코드블록 없이 순수 JSON):\n"
                '{"raw_note": "현장 관찰 내용 요약 (2~3문장, 자연스러운 한국어)", '
                '"official_note": "공단 정기평가 제출용 공식 기록 문체 (~함, ~관찰됨, ~지원함 형식 2~4문장)"}'
            )
            client = _get_genai_client(api_key)
            img_part = genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type or "image/jpeg")
            resp = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=[img_part, prompt],
            )
            raw_resp = (getattr(resp, "text", None) or "").strip()
            parsed = _extract_json_block(raw_resp)
            if parsed and (parsed.get("raw_note") or parsed.get("official_note")):
                raw_n = str(parsed.get("raw_note", "")).strip()
                off_n = str(parsed.get("official_note", "")).strip() or raw_n
                return raw_n or off_n, off_n, f"Gemini 2.5 Flash Vision ({purpose})"
            if raw_resp:
                return raw_resp, raw_resp, f"Gemini 2.5 Flash Vision ({purpose})"
        except Exception as exc:
            fallback_raw = f"[사진 첨부 확인 - {purpose}] 현장 증빙 사진이 정상 첨부되었습니다. (Gemini Vision 일시 오류: {exc})"
            fallback_off = f"[{purpose}] 현장 증빙 사진을 촬영·첨부하였으며 관련 급여제공 및 점검 상태를 확인함."
            return fallback_raw, fallback_off, "기본 사진 판독 안내 (Fallback)"

    # API 키 미설정 시 안전 Fallback
    fallback_templates = {
        "식사 섭취량 판독": (
            "식사 현장 사진 첨부됨. 식판 잔반 및 섭취 상태를 확인하여 기록함.",
            "급식 제공 및 식사 섭취 상태를 현장 사진으로 확인하였으며, 전반적 섭취 양상을 기록·관리함.",
        ),
        "처방전·약봉투 OCR 추출": (
            "처방전/약봉투 사진 첨부됨. 투약 시간 및 복용법을 확인하여 투약 관리에 반영함.",
            "처방전 및 투약 내역을 사진 증빙으로 확인하였으며, 정시·정량 투약 지원 및 간호 파트 공유를 실시함.",
        ),
        "피부·욕창·안전점검 판독": (
            "피부 상태 또는 시설 안전·소독 현장 사진 첨부됨. 특이사항 및 안전 상태를 점검함.",
            "현장 사진 증빙을 통해 피부 위생/시설 안전 및 방역 상태를 점검하였으며 이상 유무를 확인함.",
        ),
        "프로그램 활동 요약": (
            "프로그램 활동 현장 사진 첨부됨. 어르신들이 적극적으로 활동에 참여하는 모습을 확인함.",
            "인지·여가 프로그램 진행 현장을 사진으로 증빙하였으며, 어르신들의 긍정적 참여 반응을 확인함.",
        ),
    }
    raw_fb, off_fb = fallback_templates.get(
        purpose,
        (
            "현장 증빙 사진이 첨부됨. (사이드바에 GEMINI_API_KEY를 설정하면 AI가 사진 내용을 자동 판독·OCR 추출합니다.)",
            "현장 증빙 사진을 촬영·첨부하였으며 급여제공 및 상태 확인을 완료함.",
        ),
    )
    return raw_fb, off_fb, "기본 보정 모드 (API 키 미설정)"


# ==============================================================================
# 3. AI 공단 평가·현지조사 사전 감사관 (Mock Audit)
# ==============================================================================
def _rule_based_audit(
    residents_df: pd.DataFrame,
    care_df: pd.DataFrame,
) -> dict[str, Any]:
    """규칙 기반 사전 감사 (복붙, 이상징후 간호인계 누락, 주의사항 불일치, 보호자연락 누락)."""
    high_risks: list[dict[str, str]] = []
    medium_risks: list[dict[str, str]] = []
    good_points: list[str] = []

    if care_df.empty:
        return {
            "score": 85,
            "high_risks": [],
            "medium_risks": [
                {
                    "category": "기록 건수 부족",
                    "target": "전체",
                    "detail": "선택한 기간 내 일일상태 및 케어 기록이 없습니다.",
                    "suggestion": "매일 어르신별 식사·배설·상태변화 기록을 누락 없이 작성해 주세요.",
                }
            ],
            "good_points": ["시트 연동 및 기본 서식 구조가 정상적으로 준비되어 있습니다."],
        }

    # 1) 동일 문구 복붙 의심 적발
    notes_series = care_df.apply(
        lambda r: (str(r.get("특이사항_공식문체", "")).strip() or str(r.get("특이사항_음성원문", "")).strip()),
        axis=1,
    )
    valid_notes = [n for n in notes_series.tolist() if len(n) >= 12]
    counts = Counter(valid_notes)
    dup_found = False
    for text, cnt in counts.items():
        if cnt >= 2:
            dup_found = True
            high_risks.append(
                {
                    "category": "① 동일 문구 복사·붙여넣기 의심",
                    "target": f"동일 문구 {cnt}건 반복",
                    "detail": f'"{text[:55]}{"..." if len(text) > 55 else ""}" 문구가 {cnt}회 중복 사용되었습니다.',
                    "suggestion": "공단 현지조사 시 복붙 기록은 감점 사유입니다. 어르신별 당일 구체적 반응·시간·지원 내용을 차별화해 기록하세요.",
                }
            )
    if not dup_found:
        good_points.append("동일 문구 반복(복붙) 의심 사례가 발견되지 않아 기록의 개별성이 양호합니다.")

    # 2) 이상징후 대비 간호인계/후속조치 누락
    alert_keywords = ("거부", "설사", "낙상", "넘어", "발열", "고열", "열이", "기침", "호흡곤란", "구토", "출혈", "타박", "욕창")
    missing_handoff_cnt = 0
    for _, row in care_df.iterrows():
        meal = str(row.get("식사_섭취량", "")).strip()
        excr = str(row.get("배설_상태", "")).strip()
        note = str(row.get("특이사항_공식문체", "")).strip() or str(row.get("특이사항_음성원문", "")).strip()
        nursing_flag = bool(row.get("간호인계_필요_bool", False))
        has_symptom = (meal == "거부") or (excr in ("설사", "변비")) or any(kw in note for kw in alert_keywords)
        if has_symptom and not nursing_flag:
            missing_handoff_cnt += 1
            if missing_handoff_cnt <= 5:
                high_risks.append(
                    {
                        "category": "② 이상징후 대비 간호인계 누락",
                        "target": f"{row.get('수급자코드', '')} ({row.get('작성일시', '')})",
                        "detail": f"식사({meal})·배설({excr}) 또는 특이사항에 이상징후가 있으나 '간호인계_필요'가 미체크 상태입니다.",
                        "suggestion": "이상징후 발생 시 간호인계 체크 및 활력징후 측정·관찰 후속조치 내용을 반드시 함께 기재하세요.",
                    }
                )
    if missing_handoff_cnt == 0:
        good_points.append("이상징후 발생 건에 대한 간호인계 연계 누락이 없습니다.")

    # 3) 수급자 주의사항_요약 대비 케어 기록 불일치 점검
    caution_gap_cnt = 0
    if not residents_df.empty:
        res_map = {
            str(r.get("수급자코드", "")).strip(): r
            for _, r in residents_df.iterrows()
            if str(r.get("수급자코드", "")).strip()
        }
        for res_code, grp in care_df.groupby("수급자코드"):
            res_code_s = str(res_code).strip()
            r_info = res_map.get(res_code_s)
            if r_info is None:
                continue
            caution = str(r_info.get("주의사항_요약", "")).strip()
            all_notes_joined = " ".join(
                (str(x.get("특이사항_공식문체", "")) + " " + str(x.get("특이사항_음성원문", "")))
                for _, x in grp.iterrows()
            )
            if "연하곤란" in caution and not any(k in all_notes_joined for k in ("연하", "다진", "죽", "천천히", "사레", "식사")):
                caution_gap_cnt += 1
                medium_risks.append(
                    {
                        "category": "③ 주의사항 대비 케어 기록 보완 필요",
                        "target": res_code_s,
                        "detail": f"주의사항({caution})이 등록되어 있으나 기간 내 연하곤란 식사지원·사레 관찰 언급이 부족합니다.",
                        "suggestion": "다진식/연식 제공 여부, 식사 시 자세 유지 및 사레 발생 여부를 명시해 주세요.",
                    }
                )
            if "낙상" in caution and not any(k in all_notes_joined for k in ("낙상", "부축", "보행", "난간", "안전")):
                caution_gap_cnt += 1
                medium_risks.append(
                    {
                        "category": "③ 주의사항 대비 케어 기록 보완 필요",
                        "target": res_code_s,
                        "detail": f"주의사항({caution}) 대상자이나 낙상예방·보행 부축·침상난간 확인 기록이 확인되지 않습니다.",
                        "suggestion": "보행 시 근접 부축, 침상 난간 점검 등 낙상예방 조치 내용을 기록에 포함하세요.",
                    }
                )
            # 4) 보호자_연락주기 대비 보호자안내 누락 의심
            cycle = str(r_info.get("보호자_연락주기", "")).strip()
            guard_cnt = int(grp["보호자안내_필요_bool"].sum()) if "보호자안내_필요_bool" in grp.columns else 0
            if cycle and guard_cnt == 0 and len(grp) >= 2:
                medium_risks.append(
                    {
                        "category": "④ 보호자 연락주기 대비 안내 누락 의심",
                        "target": f"{res_code_s} (연락주기: {cycle})",
                        "detail": f"조회 기간 내 기록 {len(grp)}건 중 보호자안내 기록이 0건입니다.",
                        "suggestion": f"정기 연락주기({cycle})에 맞춰 보호자 안부 공유 후 '보호자안내_필요' 체크 및 E3_수급자권리 증빙을 남기세요.",
                    }
                )

    if caution_gap_cnt == 0:
        good_points.append("수급자별 주요 주의사항(낙상·연하곤란 등)과 케어 기록 간 정합성이 전반적으로 양호합니다.")

    # 점수 산출
    score = 100 - len(high_risks) * 14 - len(medium_risks) * 6
    score = max(35, min(100, score))

    return {
        "score": score,
        "high_risks": high_risks,
        "medium_risks": medium_risks,
        "good_points": good_points,
    }


def run_mock_audit(
    residents_df: pd.DataFrame,
    care_df: pd.DataFrame,
    program_df: pd.DataFrame,
    safety_df: pd.DataFrame,
    meeting_df: pd.DataFrame,
    period_label: str,
    facility_name: str,
    facility_profile: dict[str, Any],
) -> dict[str, Any]:
    """공단 평가·현지조사 사전 모의감사 (규칙 기반 전수점검 + Gemini 2.5 Flash 심층 진단)."""
    base = _rule_based_audit(residents_df, care_df)
    total_checked = len(care_df) + len(program_df) + len(safety_df) + len(meeting_df)

    api_key, _ = get_gemini_api_key_and_source()
    if api_key and genai is not None and not care_df.empty:
        try:
            # 최근 최대 35건 요약 전달
            sample_care = care_df.tail(35)[
                [
                    c
                    for c in [
                        "기록ID",
                        "작성일시",
                        "수급자코드",
                        "식사_섭취량",
                        "배설_상태",
                        "특이사항_공식문체",
                        "간호인계_필요",
                        "보호자안내_필요",
                        "결재상태",
                    ]
                    if c in care_df.columns
                ]
            ].to_dict(orient="records")
            sample_res = (
                residents_df[
                    [c for c in ["수급자코드", "상태", "등급", "주의사항_요약", "보호자_연락주기"] if c in residents_df.columns]
                ].to_dict(orient="records")
                if not residents_df.empty
                else []
            )

            prompt = (
                f"당신은 국민건강보험공단 장기요양기관 정기평가 및 현지조사 수석 평가위원입니다.\n"
                f"기관명: {facility_name} ({facility_profile['short_name']} / {facility_profile['benefit_type']})\n"
                f"감사 대상 기간: {period_label} (일일케어 {len(care_df)}건, 프로그램 {len(program_df)}건, 환경안전 {len(safety_df)}건, 회의교육 {len(meeting_df)}건)\n\n"
                f"[수급자 마스터]\n{json.dumps(sample_res, ensure_ascii=False)}\n\n"
                f"[일일케어 기록 샘플]\n{json.dumps(sample_care, ensure_ascii=False)}\n\n"
                f"[1차 자동 규칙 점검 결과]\n{json.dumps(base, ensure_ascii=False)}\n\n"
                "위 데이터를 평가위원 관점에서 종합 진단하고 아래 순수 JSON 형식으로만 답하세요:\n"
                "{\n"
                '  "score": 0~100 사이 정수,\n'
                '  "summary": "시설장에게 보고하는 2~3문장 총평",\n'
                '  "high_risks": [{"category": "항목명", "target": "대상", "detail": "문제점", "suggestion": "구체적 수정 권장 문안"}],\n'
                '  "medium_risks": [{"category": "항목명", "target": "대상", "detail": "주의사항", "suggestion": "보완 방안"}],\n'
                '  "good_points": ["양호한 점 1", "양호한 점 2"]\n'
                "}"
            )
            client = _get_genai_client(api_key)
            resp = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
            parsed = _extract_json_block(getattr(resp, "text", "") or "")
            if parsed and isinstance(parsed.get("score"), (int, float)):
                score = max(0, min(100, int(parsed["score"])))
                return {
                    "score": score,
                    "grade_label": "우수 (안전)" if score >= 85 else ("보통 (주의 보완)" if score >= 70 else "위험 (즉시 보완)"),
                    "summary": str(parsed.get("summary", "")).strip() or "AI 공단 모의감사 진단이 완료되었습니다.",
                    "high_risks": parsed.get("high_risks") or base["high_risks"],
                    "medium_risks": parsed.get("medium_risks") or base["medium_risks"],
                    "good_points": parsed.get("good_points") or base["good_points"],
                    "engine": "Gemini 2.5 Flash 수석 평가위원 AI",
                    "total_checked": total_checked,
                    "period_label": period_label,
                }
        except Exception:
            pass

    score = base["score"]
    return {
        "score": score,
        "grade_label": "우수 (안전)" if score >= 85 else ("보통 (주의 보완)" if score >= 70 else "위험 (즉시 보완)"),
        "summary": (
            f"{facility_name}({facility_profile['short_name']})의 {period_label} 기록 총 {total_checked}건을 "
            f"사전 감사한 결과 종합 안전 점수는 {score}점입니다. "
            f"즉시 보완 {len(base['high_risks'])}건, 주의 {len(base['medium_risks'])}건을 우선 점검해 주세요."
        ),
        "high_risks": base["high_risks"],
        "medium_risks": base["medium_risks"],
        "good_points": base["good_points"],
        "engine": "공단 평가 규칙 기반 자동 감사 엔진 (API 키 미설정 Fallback)",
        "total_checked": total_checked,
        "period_label": period_label,
    }


# ==============================================================================
# 4. AI 어르신 상태변화 추이 & 조기경보
# ==============================================================================
def analyze_resident_health_trend(
    resident_info: dict[str, Any],
    resident_logs_df: pd.DataFrame,
    period_label: str,
    facility_profile: dict[str, Any],
) -> dict[str, Any]:
    """특정 수급자의 최근 기록 추이를 분석해 조기경보와 대응 방안을 제시합니다."""
    res_code = str(resident_info.get("수급자코드", "")).strip()
    caution = str(resident_info.get("주의사항_요약", "")).strip() or "특이 주의사항 없음"
    grade = str(resident_info.get("등급", "")).strip()

    total = len(resident_logs_df)
    low_meal = 0
    excr_issue = 0
    nursing_cnt = 0
    if not resident_logs_df.empty:
        low_meal = int(resident_logs_df["식사_섭취량"].astype(str).isin(["1/2미만", "거부"]).sum())
        excr_issue = int(resident_logs_df["배설_상태"].astype(str).isin(["변비", "설사"]).sum())
        if "간호인계_필요_bool" in resident_logs_df.columns:
            nursing_cnt = int(resident_logs_df["간호인계_필요_bool"].sum())

    # 기본 위험 신호 감지
    warnings: list[str] = []
    actions: list[str] = []
    if low_meal >= 2:
        warnings.append(f"식사 섭취 저하(1/2미만·거부)가 {low_meal}회 관찰되어 탈수·영양부족·연하곤란 위험이 있습니다.")
        actions.append("간호 집중관찰 및 수분 섭취량 체크, 연식/다진식 식이 조정 검토")
    if excr_issue >= 2:
        warnings.append(f"배설 이상(변비·설사)이 {excr_issue}회 반복되어 소화기·수분 관리가 필요합니다.")
        actions.append("계약의사 진료 연계 및 복부 상태·수분 섭취 모니터링")
    if nursing_cnt >= 1:
        warnings.append(f"기간 내 간호인계 요청이 {nursing_cnt}건 발생해 상태변화 추적 관리가 필요합니다.")
        actions.append("간호 파트 경과 기록 확인 및 급여제공계획 재수립 여부 검토")
    if not warnings:
        warnings.append("조회 기간 내 급격한 악화 징후는 뚜렷하지 않으며 전반적으로 안정적인 상태입니다.")
        actions.append("현행 급여제공계획 유지 및 낙상·감염 예방 일상 관찰 지속")

    risk_level = "🔴 고위험 (즉시 대응)" if (low_meal >= 2 or excr_issue >= 2) else ("🟠 주의 관찰" if nursing_cnt >= 1 else "🟢 안정")

    api_key, _ = get_gemini_api_key_and_source()
    if api_key and genai is not None and not resident_logs_df.empty:
        try:
            logs_sample = resident_logs_df.tail(25)[
                [c for c in ["작성일시", "식사_섭취량", "배설_상태", "특이사항_공식문체", "간호인계_필요", "보호자안내_필요"] if c in resident_logs_df.columns]
            ].to_dict(orient="records")
            prompt = (
                f"당신은 대한민국 {facility_profile['short_name']}의 노인전문간호사·사회복지사입니다.\n"
                f"대상 어르신: {res_code} ({grade}), 주의사항: {caution}\n"
                f"분석 기간: {period_label} (총 {total}건)\n"
                f"[누적 기록]\n{json.dumps(logs_sample, ensure_ascii=False)}\n\n"
                "식사·배설·신체/정서 미세 변화와 탈수·연하곤란·낙상·우울 조기징후를 분석해 아래 순수 JSON으로만 답하세요:\n"
                "{\n"
                '  "risk_level": "🔴 고위험 (즉시 대응)" 또는 "🟠 주의 관찰" 또는 "🟢 안정",\n'
                '  "summary": "전반적인 상태변화 추이 2~3문장 요약",\n'
                '  "warnings": ["조기경보 징후 1", "조기경보 징후 2"],\n'
                '  "actions": ["계약의사 진료 / 간호 집중관찰 / 급여제공계획 재수립 등 구체적 대응 방안 1", "대응 방안 2"]\n'
                "}"
            )
            client = _get_genai_client(api_key)
            resp = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
            parsed = _extract_json_block(getattr(resp, "text", "") or "")
            if parsed and parsed.get("summary"):
                return {
                    "risk_level": str(parsed.get("risk_level", risk_level)),
                    "summary": str(parsed.get("summary", "")).strip(),
                    "warnings": parsed.get("warnings") or warnings,
                    "actions": parsed.get("actions") or actions,
                    "metrics": {"total": total, "low_meal": low_meal, "excr_issue": excr_issue, "nursing_cnt": nursing_cnt},
                    "engine": "Gemini 2.5 Flash 임상·케어 추이 분석 AI",
                }
        except Exception:
            pass

    return {
        "risk_level": risk_level,
        "summary": (
            f"{res_code} 어르신({grade})의 {period_label} 기록 {total}건을 분석한 결과, "
            f"식사 저하 {low_meal}건, 배설 이상 {excr_issue}건, 간호인계 {nursing_cnt}건이 확인되었습니다. "
            f"등록된 주의사항({caution})을 중심으로 세심한 관찰이 권장됩니다."
        ),
        "warnings": warnings,
        "actions": actions,
        "metrics": {"total": total, "low_meal": low_meal, "excr_issue": excr_issue, "nursing_cnt": nursing_cnt},
        "engine": "표준 상태추이 분석 엔진 (API 키 미설정 Fallback)",
    }


# ==============================================================================
# 5. AI 보호자 안심 리포트 (카톡·문자 발송용) 원클릭 생성
# ==============================================================================
def generate_guardian_report(
    resident_info: dict[str, Any],
    care_logs_df: pd.DataFrame,
    program_logs_df: pd.DataFrame,
    period_label: str,
    tone: str,
    facility_name: str,
    facility_profile: dict[str, Any],
) -> tuple[str, str]:
    """수급자 기록을 종합해 카카오톡·문자 발송용 보호자 안부 리포트를 생성합니다."""
    res_code = str(resident_info.get("수급자코드", "")).strip()
    # 코드에서 이름 부분만 부드럽게 추출 (예: R01_김O순 -> 김O순)
    display_name = res_code.split("_", 1)[1] if "_" in res_code else res_code

    care_records = (
        care_logs_df.tail(20)[
            [c for c in ["작성일시", "식사_섭취량", "배설_상태", "특이사항_공식문체"] if c in care_logs_df.columns]
        ].to_dict(orient="records")
        if not care_logs_df.empty
        else []
    )
    prg_names: list[str] = []
    if not program_logs_df.empty and "참여_수급자목록" in program_logs_df.columns:
        matched_prg = program_logs_df[
            program_logs_df["참여_수급자목록"].astype(str).str.contains(res_code, regex=False, na=False)
        ]
        if not matched_prg.empty and "프로그램명" in matched_prg.columns:
            prg_names = [str(p).strip() for p in matched_prg["프로그램명"].tolist() if str(p).strip()]

    api_key, _ = get_gemini_api_key_and_source()
    if api_key and genai is not None:
        try:
            prompt = (
                f"당신은 '{facility_name}'({facility_profile['short_name']})의 따뜻한 사회복지사입니다.\n"
                f"{display_name} 어르신의 {period_label} 생활 기록을 바탕으로 보호자님께 카카오톡·문자로 바로 보낼 수 있는 안부 리포트를 작성해 주세요.\n"
                f"- 어조: {tone}\n"
                f"- 참여 프로그램: {', '.join(prg_names) if prg_names else '일상 여가·신체 활동'}\n"
                f"- 최근 케어 기록: {json.dumps(care_records, ensure_ascii=False)}\n\n"
                "규칙:\n"
                "1. 보호자님이 읽고 깊이 안심하실 수 있도록 식사·컨디션·프로그램 참여 모습을 구체적이면서도 따뜻하게 담아주세요.\n"
                "2. 과장하거나 기록에 없는 사실은 지어내지 마세요.\n"
                "3. 카카오톡 메시지로 바로 붙여넣기 좋게 적절한 줄바꿈과 은은한 이모지(2~4개)를 사용해 주세요.\n"
                "4. 본문 메시지 텍스트만 출력하세요."
            )
            client = _get_genai_client(api_key)
            resp = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
            msg = (getattr(resp, "text", None) or "").strip()
            if msg:
                return msg, f"Gemini 2.5 Flash ({tone})"
        except Exception:
            pass

    # API 키 미설정 시 정성스러운 한국어 템플릿 Fallback
    meal_summary = "대체로 고르게 잘 드시고 계십니다"
    if not care_logs_df.empty and "식사_섭취량" in care_logs_df.columns:
        meals = care_logs_df["식사_섭취량"].astype(str).tolist()
        good_meals = sum(1 for m in meals if m in ("전량", "1/2이상"))
        if good_meals == len(meals):
            meal_summary = "매 끼니 남김없이 맛있게 잘 드시고 계십니다"
        elif good_meals < len(meals) / 2:
            meal_summary = "식사량이 다소 적은 날이 있어 기호에 맞춰 세심히 챙겨드리고 있습니다"

    prg_line = (
        f"'{', '.join(prg_names[:3])}' 등 프로그램에도 즐겁게 함께하시며 활기찬 시간을 보내셨습니다."
        if prg_names
        else "일상 산책과 여가 활동에도 편안하게 참여하며 안정된 하루를 보내고 계십니다."
    )

    if "간결" in tone:
        msg = (
            f"[{facility_name} {period_label} 안부 안내]\n"
            f"안녕하세요, 보호자님. {display_name} 어르신 근황 전해드립니다.\n\n"
            f"• 식사: {meal_summary}.\n"
            f"• 활동: {prg_line}\n"
            f"• 종합: 기록 {len(care_logs_df)}건 기준 전반적 컨디션을 세심히 살피고 있습니다.\n\n"
            f"궁금하신 점은 언제든 편하게 연락 주세요. 감사합니다. — {facility_name} 드림"
        )
    else:
        msg = (
            f"안녕하세요, 보호자님 🌿\n"
            f"{facility_name}입니다. {period_label} 동안 {display_name} 어르신께서 지내신 따뜻한 소식을 전해드립니다.\n\n"
            f"🍚 식사 및 건강 상태\n"
            f"어르신께서는 {meal_summary}. 저희 직원들이 매일 컨디션과 안전을 꼼꼼히 살피며 편안하게 모시고 있습니다.\n\n"
            f"🎨 일상 및 프로그램 참여\n"
            f"{prg_line}\n\n"
            f"늘 믿고 맡겨주셔서 진심으로 감사드리며, 보호자님 댁내에도 평안과 건강이 가득하시길 바랍니다. "
            f"면회나 궁금하신 사항은 언제든 편하게 연락 주세요 😊\n\n"
            f"- {facility_name} 직원 일동 드림 -"
        )

    return msg, f"표준 보호자 리포트 템플릿 ({tone} · API 키 미설정)"
