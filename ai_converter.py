"""공단 정기평가 공식 문체 변환 모듈 (Gemini API + 요양 실무 표준 Fallback 엔진)."""

from __future__ import annotations

import os
import re
from typing import Any

import requests
import streamlit as st


def _get_gemini_api_key() -> str | None:
    """st.secrets 또는 환경변수에서 GEMINI_API_KEY를 조회합니다."""
    try:
        key = st.secrets.get("GEMINI_API_KEY")
        if key and str(key).strip():
            return str(key).strip()
    except Exception:
        pass
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    return env_key or None


def _call_gemini_api(
    api_key: str,
    raw_text: str,
    log_type: str,
    context: dict[str, Any] | None = None,
    facility_profile: dict[str, Any] | None = None,
) -> str:
    """Gemini REST API를 호출해 구어체 원문을 기관 유형별 공단 평가용 공식 문체로 변환합니다."""
    ctx_lines = []
    if context:
        for k, v in context.items():
            if v:
                ctx_lines.append(f"- {k}: {v}")
    ctx_block = "\n".join(ctx_lines) if ctx_lines else "없음"

    org_type = facility_profile.get("short_name", "장기요양기관") if facility_profile else "장기요양기관"
    benefit_type = facility_profile.get("benefit_type", "장기요양급여") if facility_profile else "장기요양급여"

    prompt = (
        f"당신은 대한민국 {org_type}({benefit_type}) 국민건강보험공단 정기평가 전문 사회복지사·간호사입니다.\n"
        f"아래 현장 직원의 구어체 메모를 '{org_type} - {log_type}' 공단 정기평가 만점 기준의 객관적이고 전문적인 "
        "공식 기록 문체(~함, ~관찰됨, ~지원함, ~조치함 등 개조식/보고체)로 다듬어 주세요.\n"
        "규칙:\n"
        "1. 원문에 없는 사실(수치, 약물, 진단 등)은 절대 지어내지 마세요.\n"
        "2. 해당 기관 유형(시설급여: 24시간 생활케어·낙상예방 / 주야간보호: 송영안전·인지신체활동 / 방문급여: 방문시간·자립지원·생활도움)의 평가 기준에 자연스럽게 부합하도록 표현하세요.\n"
        "3. 간결하고 명확하게 2~4문장 이내로 작성하세요.\n"
        "4. 마크다운 기호나 불필요한 설명 없이 변환된 공식 기록 문장만 출력하세요.\n\n"
        f"[참고 정보]\n{ctx_block}\n\n"
        f"[현장 원문]\n{raw_text.strip()}"
    )

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.25,
            "maxOutputTokens": 400,
        },
    }
    resp = requests.post(url, json=payload, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError("Empty Gemini response")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise ValueError("Blank Gemini text")
    return text


def _fallback_formal_convert(
    raw_text: str,
    log_type: str,
    context: dict[str, Any] | None = None,
    facility_profile: dict[str, Any] | None = None,
) -> str:
    """API 키가 없을 때도 즉시 동작하는 기관 유형별 요양 실무 표준 문체 보정 엔진."""
    text = re.sub(r"\s+", " ", raw_text.strip())
    if not text:
        return ""

    # 구어체 -> 공단 평가용 공식 표현 치환 규칙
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
    """구어체 원문을 기관 유형별 공단 평가용 공식 문체로 변환합니다."""
    if not raw_text or not raw_text.strip():
        return "", "입력 내용 없음"

    api_key = _get_gemini_api_key()
    if api_key:
        try:
            converted = _call_gemini_api(api_key, raw_text, log_type, context, facility_profile)
            return converted, "Gemini AI"
        except Exception:
            pass

    converted = _fallback_formal_convert(raw_text, log_type, context, facility_profile)
    benefit_tag = facility_profile.get("benefit_type", "표준") if facility_profile else "표준"
    return converted, f"요양 실무 표준 문체 엔진 ({benefit_tag})"
