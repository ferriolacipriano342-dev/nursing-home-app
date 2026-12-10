"""원클릭 실시간 음성 입력 & 프리미엄 모바일/PC 무선 카메라 뷰파인더 위젯 모듈."""

from __future__ import annotations

import json
from typing import Any

import streamlit as st
import streamlit.components.v1 as components


def render_voice_input_widget(target_label_hint: str, widget_id: str) -> None:
    """원클릭 시작/종료 실시간 한국어 음성 입력 토글 버튼 + 보조 음성 녹음기."""
    safe_target = json.dumps(target_label_hint, ensure_ascii=False)
    safe_id = json.dumps(widget_id, ensure_ascii=False)

    html_code = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
        font-family: 'Pretendard', 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif;
        background: transparent;
        padding: 2px 2px 6px 2px;
        overflow: hidden;
    }}
    .voice-wrap {{
        width: 100%;
    }}
    .voice-btn {{
        width: 100%;
        min-height: 56px;
        padding: 13px 20px;
        border: none;
        border-radius: 14px;
        background: linear-gradient(135deg, #1E3A5F 0%, #0F766E 100%);
        color: #FFFFFF;
        font-size: 16.5px;
        font-weight: 800;
        letter-spacing: -0.01em;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 10px;
        box-shadow: 0 6px 18px rgba(15, 118, 110, 0.26);
        transition: transform 0.14s ease, box-shadow 0.18s ease, background 0.2s ease;
    }}
    .voice-btn:hover {{
        transform: translateY(-1px);
        box-shadow: 0 8px 22px rgba(15, 118, 110, 0.34);
    }}
    .voice-btn:active {{
        transform: translateY(0px);
    }}
    .voice-btn.recording {{
        background: linear-gradient(135deg, #DC2626 0%, #F43F5E 100%);
        animation: pulseRing 1.45s infinite;
    }}
    @keyframes pulseRing {{
        0%   {{ box-shadow: 0 0 0 0 rgba(244, 63, 94, 0.65); }}
        70%  {{ box-shadow: 0 0 0 14px rgba(244, 63, 94, 0); }}
        100% {{ box-shadow: 0 0 0 0 rgba(244, 63, 94, 0); }}
    }}
    .rec-dot {{
        width: 11px;
        height: 11px;
        border-radius: 50%;
        background: #FFFFFF;
        display: none;
        animation: blinkDot 0.9s infinite;
    }}
    .voice-btn.recording .rec-dot {{
        display: inline-block;
    }}
    @keyframes blinkDot {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.25; }}
    }}
    .live-box {{
        display: none;
        margin-top: 9px;
        background: #FFF1F2;
        border: 1.5px solid #FDA4AF;
        border-radius: 12px;
        padding: 10px 14px;
        color: #881337;
        font-size: 14.5px;
        line-height: 1.5;
        min-height: 46px;
        max-height: 82px;
        overflow-y: auto;
    }}
    .live-box.visible {{
        display: block;
    }}
    .live-label {{
        font-size: 12px;
        font-weight: 800;
        color: #BE123C;
        margin-bottom: 3px;
    }}
    .status-msg {{
        display: none;
        margin-top: 8px;
        padding: 8px 12px;
        border-radius: 10px;
        font-size: 13.5px;
        font-weight: 700;
    }}
    .status-msg.ok {{
        display: block;
        background: #ECFDF5;
        border: 1px solid #6EE7B7;
        color: #065F46;
    }}
    .status-msg.warn {{
        display: block;
        background: #FFFBEB;
        border: 1px solid #FCD34D;
        color: #92400E;
    }}
</style>
</head>
<body>
<div class="voice-wrap">
    <button id="voiceBtn" class="voice-btn" type="button">
        <span class="rec-dot"></span>
        <span id="btnLabel">🎙️ 음성 입력 시작 (터치 후 말씀하세요)</span>
    </button>
    <div id="liveBox" class="live-box">
        <div class="live-label">🔴 실시간 음성 인식 자막</div>
        <div id="liveText">말씀하시면 여기에 실시간으로 표시됩니다...</div>
    </div>
    <div id="statusMsg" class="status-msg"></div>
</div>

<script>
(function() {{
    const TARGET_LABEL = {safe_target};
    const WIDGET_ID = {safe_id};
    const btn = document.getElementById('voiceBtn');
    const btnLabel = document.getElementById('btnLabel');
    const liveBox = document.getElementById('liveBox');
    const liveText = document.getElementById('liveText');
    const statusMsg = document.getElementById('statusMsg');

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    let recognition = null;
    let isRecording = false;
    let finalTranscript = '';
    let interimTranscript = '';

    function showStatus(text, type) {{
        statusMsg.textContent = text;
        statusMsg.className = 'status-msg ' + type;
    }}

    function clearStatus() {{
        statusMsg.className = 'status-msg';
        statusMsg.textContent = '';
    }}

    function syncToStreamlitTextarea(spokenText) {{
        const cleaned = (spokenText || '').trim();
        if (!cleaned) return false;
        try {{
            const parentWin = window.parent;
            const doc = parentWin.document;
            const textareas = Array.from(doc.querySelectorAll('textarea'));
            let target = textareas.find(el => (el.getAttribute('aria-label') || '').includes(TARGET_LABEL));
            if (!target && textareas.length > 0) target = textareas[0];
            if (!target) return false;

            const prev = (target.value || '').trim();
            const nextVal = prev ? (prev + ' ' + cleaned) : cleaned;

            const proto = parentWin.HTMLTextAreaElement && parentWin.HTMLTextAreaElement.prototype;
            const setter = proto ? Object.getOwnPropertyDescriptor(proto, 'value')?.set : null;
            if (setter) {{
                setter.call(target, nextVal);
            }} else {{
                target.value = nextVal;
            }}

            target.focus();
            target.dispatchEvent(new parentWin.Event('input', {{ bubbles: true }}));
            target.dispatchEvent(new parentWin.Event('change', {{ bubbles: true }}));
            setTimeout(() => {{
                try {{ target.blur(); }} catch (e) {{}}
            }}, 40);
            return true;
        }} catch (err) {{
            console.error('Textarea sync error:', err);
            return false;
        }}
    }}

    function setIdleUI() {{
        isRecording = false;
        btn.classList.remove('recording');
        btnLabel.textContent = '🎙️ 음성 입력 시작 (터치 후 말씀하세요)';
        liveBox.classList.remove('visible');
    }}

    function setRecordingUI() {{
        isRecording = true;
        btn.classList.add('recording');
        btnLabel.textContent = '⏹️ 음성 입력 종료 (말씀을 듣고 있습니다...)';
        liveBox.classList.add('visible');
        liveText.textContent = '말씀하시면 여기에 실시간으로 표시됩니다...';
        clearStatus();
    }}

    if (!SpeechRecognition) {{
        btn.addEventListener('click', function() {{
            showStatus('⚠️ 이 브라우저는 실시간 음성인식을 지원하지 않습니다. 아래 [🎤 보조 음성 녹음기] 또는 키보드 마이크를 사용해 주세요.', 'warn');
        }});
        return;
    }}

    btn.addEventListener('click', function() {{
        if (!isRecording) {{
            finalTranscript = '';
            interimTranscript = '';
            try {{
                recognition = new SpeechRecognition();
                recognition.lang = 'ko-KR';
                recognition.continuous = true;
                recognition.interimResults = true;

                recognition.onstart = function() {{
                    setRecordingUI();
                }};

                recognition.onresult = function(event) {{
                    interimTranscript = '';
                    for (let i = event.resultIndex; i < event.results.length; i++) {{
                        const t = event.results[i][0].transcript;
                        if (event.results[i].isFinal) {{
                            finalTranscript += t + ' ';
                        }} else {{
                            interimTranscript += t;
                        }}
                    }}
                    const combined = (finalTranscript + interimTranscript).trim();
                    liveText.textContent = combined || '듣고 있습니다...';
                }};

                recognition.onerror = function(event) {{
                    if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {{
                        showStatus('⚠️ 마이크 권한이 차단되어 있습니다. 브라우저 주소창 자물쇠에서 마이크를 허용해 주세요.', 'warn');
                    }} else if (event.error !== 'no-speech' && event.error !== 'aborted') {{
                        showStatus('⚠️ 음성 인식 오류(' + event.error + '). 다시 시도하거나 아래 보조 녹음기를 사용해 주세요.', 'warn');
                    }}
                    setIdleUI();
                }};

                recognition.onend = function() {{
                    const combined = (finalTranscript + ' ' + interimTranscript).trim();
                    setIdleUI();
                    if (combined) {{
                        const ok = syncToStreamlitTextarea(combined);
                        if (ok) {{
                            showStatus('✅ 인식 완료! 아래 입력창에 자동 반영되었습니다: "' + combined.slice(0, 42) + (combined.length > 42 ? '...' : '') + '"', 'ok');
                        }} else {{
                            showStatus('⚠️ 입력창 자동 연결에 실패했습니다. 인식된 내용: ' + combined, 'warn');
                        }}
                    }}
                }};

                recognition.start();
            }} catch (e) {{
                showStatus('⚠️ 마이크 시작 중 오류가 발생했습니다: ' + e.message, 'warn');
                setIdleUI();
            }}
        }} else {{
            if (recognition) {{
                try {{ recognition.stop(); }} catch (e) {{}}
            }}
        }}
    }});
}})();
</script>
</body>
</html>
"""
    components.html(html_code, height=152, scrolling=False)

    with st.expander("🎤 브라우저 음성인식이 안 될 때 — 보조 음성 녹음기 열기"):
        if hasattr(st, "audio_input"):
            audio_val = st.audio_input(
                "🎤 보조 음성 녹음기",
                key=f"{widget_id}_audio_backup",
            )
            if audio_val is not None:
                st.audio(audio_val)
                st.caption("✅ 보조 음성이 녹음되었습니다. 재생하며 내용을 확인해 입력하실 수 있습니다.")
        else:
            st.info("현재 실행 환경의 Streamlit 버전에서는 보조 음성 녹음기를 지원하지 않습니다.")


def _render_mobile_camera_button(uploader_label_hint: str) -> None:
    """모바일 기본 전체화면 카메라(capture='environment')를 즉시 실행하는 프리미엄 버튼."""
    safe_uploader = json.dumps(uploader_label_hint, ensure_ascii=False)

    html_code = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
        font-family: 'Pretendard', 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif;
        background: transparent;
        padding: 2px;
        overflow: hidden;
    }}
    .cam-card {{
        background: #FFFFFF;
        border: 1.5px solid #E2E8F0;
        border-radius: 16px;
        padding: 16px;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
    }}
    .cam-title {{
        font-size: 15px;
        font-weight: 800;
        color: #1E3A5F;
        margin-bottom: 10px;
    }}
    .cam-btn {{
        width: 100%;
        min-height: 62px;
        padding: 14px 18px;
        border: none;
        border-radius: 14px;
        background: linear-gradient(135deg, #1E3A5F 0%, #0F766E 100%);
        color: #FFFFFF;
        font-size: 17px;
        font-weight: 800;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 10px;
        box-shadow: 0 8px 20px rgba(30, 58, 95, 0.26);
        transition: transform 0.14s ease, box-shadow 0.18s ease;
    }}
    .cam-btn:hover {{
        transform: translateY(-1px);
        box-shadow: 0 10px 24px rgba(15, 118, 110, 0.34);
    }}
    .cam-hint {{
        margin-top: 8px;
        font-size: 12.8px;
        color: #475569;
        font-weight: 600;
        text-align: center;
    }}
    .cam-status {{
        margin-top: 7px;
        font-size: 13px;
        font-weight: 700;
        text-align: center;
        color: #065F46;
        min-height: 18px;
    }}
</style>
</head>
<body>
<div class="cam-card">
    <div class="cam-title">📱 스마트폰 기본 카메라 (전체 화면 촬영)</div>
    <input id="nativeCamInput" type="file" accept="image/*" capture="environment" style="display:none;" />
    <button id="mobileCamBtn" class="cam-btn" type="button">
        📸 현장 카메라 바로 촬영
    </button>
    <div class="cam-hint">스마트폰에서 누르면 전체 화면 카메라(줌·플래시 지원)가 즉시 열립니다.</div>
    <div id="camStatus" class="cam-status"></div>
</div>

<script>
(function() {{
    const UPLOADER_HINT = {safe_uploader};
    const btn = document.getElementById('mobileCamBtn');
    const fileInput = document.getElementById('nativeCamInput');
    const statusEl = document.getElementById('camStatus');

    function findParentFileInput() {{
        const doc = window.parent.document;
        const uploaders = Array.from(doc.querySelectorAll('[data-testid="stFileUploader"]'));
        for (const box of uploaders) {{
            const txt = box.innerText || '';
            if (txt.includes(UPLOADER_HINT)) {{
                const inp = box.querySelector('input[type="file"]');
                if (inp) return inp;
            }}
        }}
        const allInputs = doc.querySelectorAll('[data-testid="stFileUploader"] input[type="file"]');
        return allInputs.length ? allInputs[allInputs.length - 1] : null;
    }}

    function compressAndInject(file) {{
        statusEl.textContent = '⏳ 사진 최적화 및 첨부 중...';
        const reader = new FileReader();
        reader.onload = function(ev) {{
            const img = new Image();
            img.onload = function() {{
                const maxDim = 1280;
                let w = img.width, h = img.height;
                if (w > maxDim || h > maxDim) {{
                    if (w >= h) {{ h = Math.round(h * maxDim / w); w = maxDim; }}
                    else {{ w = Math.round(w * maxDim / h); h = maxDim; }}
                }}
                const canvas = document.createElement('canvas');
                canvas.width = w;
                canvas.height = h;
                canvas.getContext('2d').drawImage(img, 0, 0, w, h);
                canvas.toBlob(function(blob) {{
                    if (!blob) return;
                    const now = new Date();
                    const ts = now.toISOString().replace(/[-:T.Z]/g, '').slice(0, 14);
                    const jpgFile = new window.parent.File([blob], 'mobile_cam_' + ts + '.jpg', {{ type: 'image/jpeg' }});
                    const target = findParentFileInput();
                    if (target) {{
                        const dt = new window.parent.DataTransfer();
                        dt.items.add(jpgFile);
                        target.files = dt.files;
                        target.dispatchEvent(new window.parent.Event('change', {{ bubbles: true }}));
                        statusEl.textContent = '✅ 촬영 사진이 첨부되었습니다! 아래 미리보기를 확인하세요.';
                    }} else {{
                        statusEl.textContent = '⚠️ 사진 업로더를 찾지 못했습니다. 우측 갤러리 선택을 이용해 주세요.';
                    }}
                }}, 'image/jpeg', 0.85);
            }};
            img.src = ev.target.result;
        }};
        reader.readAsDataURL(file);
    }}

    btn.addEventListener('click', function() {{
        fileInput.value = '';
        fileInput.click();
    }});

    fileInput.addEventListener('change', function() {{
        if (fileInput.files && fileInput.files[0]) {{
            compressAndInject(fileInput.files[0]);
        }}
    }});
}})();
</script>
</body>
</html>
"""
    components.html(html_code, height=176, scrolling=False)


def _render_desktop_wide_viewfinder(uploader_label_hint: str) -> None:
    """PC USB 웹캠 · Wi-Fi/블루투스 무선 카메라 · 스마트폰 무선 웹캠용 와이드 16:9 라이브 뷰파인더."""
    safe_uploader = json.dumps(uploader_label_hint, ensure_ascii=False)

    html_code = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
        font-family: 'Pretendard', 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif;
        background: transparent;
        padding: 4px 2px;
    }}
    .vf-shell {{
        background: #0F172A;
        border: 2px solid #1E3A5F;
        border-radius: 18px;
        padding: 16px;
        color: #F8FAFC;
        box-shadow: 0 12px 30px rgba(15, 23, 42, 0.24);
    }}
    .vf-topbar {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
        margin-bottom: 12px;
    }}
    .vf-badge {{
        display: inline-flex;
        align-items: center;
        gap: 7px;
        background: rgba(15, 118, 110, 0.35);
        border: 1px solid #14B8A6;
        color: #CCFBF1;
        padding: 6px 12px;
        border-radius: 999px;
        font-size: 13.5px;
        font-weight: 800;
    }}
    .live-dot {{
        width: 9px; height: 9px; border-radius: 50%; background: #EF4444;
        animation: pulseLive 1.2s infinite;
    }}
    @keyframes pulseLive {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.3; }}
    }}
    .device-select {{
        flex: 1;
        min-width: 220px;
        max-width: 480px;
        height: 44px;
        border-radius: 10px;
        border: 1.5px solid #334155;
        background: #1E293B;
        color: #FFFFFF;
        font-size: 14.5px;
        font-weight: 700;
        padding: 0 12px;
    }}
    .video-stage {{
        position: relative;
        width: 100%;
        aspect-ratio: 16 / 9;
        max-height: 460px;
        background: #020617;
        border-radius: 14px;
        overflow: hidden;
        border: 1px solid #334155;
        display: flex;
        align-items: center;
        justify-content: center;
    }}
    video {{
        width: 100%;
        height: 100%;
        object-fit: cover;
    }}
    .flash-overlay {{
        position: absolute;
        inset: 0;
        background: #FFFFFF;
        opacity: 0;
        pointer-events: none;
        transition: opacity 0.25s ease;
    }}
    .flash-overlay.flash {{
        opacity: 0.85;
        transition: none;
    }}
    .vf-controls {{
        display: flex;
        gap: 10px;
        margin-top: 14px;
        flex-wrap: wrap;
    }}
    .shutter-btn {{
        flex: 2;
        min-width: 220px;
        min-height: 58px;
        border: none;
        border-radius: 14px;
        background: linear-gradient(135deg, #0F766E 0%, #10B981 100%);
        color: #FFFFFF;
        font-size: 18px;
        font-weight: 900;
        cursor: pointer;
        box-shadow: 0 6px 18px rgba(16, 185, 129, 0.35);
    }}
    .shutter-btn:hover {{ filter: brightness(1.06); }}
    .switch-btn {{
        flex: 1;
        min-width: 150px;
        min-height: 58px;
        border: 1.5px solid #475569;
        border-radius: 14px;
        background: #1E293B;
        color: #F8FAFC;
        font-size: 15.5px;
        font-weight: 800;
        cursor: pointer;
    }}
    .switch-btn:hover {{ background: #334155; }}
    .vf-status {{
        margin-top: 10px;
        font-size: 14px;
        font-weight: 700;
        color: #A7F3D0;
        min-height: 22px;
        text-align: center;
    }}
    .vf-status.err {{ color: #FCA5A5; }}
</style>
</head>
<body>
<div class="vf-shell">
    <div class="vf-topbar">
        <div class="vf-badge"><span class="live-dot"></span> LIVE 16:9 와이드 뷰파인더</div>
        <select id="cameraSelect" class="device-select">
            <option value="">카메라 장치 검색 중...</option>
        </select>
    </div>

    <div class="video-stage">
        <video id="videoEl" autoplay playsinline muted></video>
        <div id="flashEl" class="flash-overlay"></div>
    </div>

    <div class="vf-controls">
        <button id="shutterBtn" class="shutter-btn" type="button">📸 찰칵! 현재 화면 촬영하기</button>
        <button id="switchBtn" class="switch-btn" type="button">🔄 카메라 전환</button>
    </div>
    <div id="vfStatus" class="vf-status">카메라 권한을 확인하는 중입니다...</div>
</div>

<script>
(function() {{
    const UPLOADER_HINT = {safe_uploader};
    const video = document.getElementById('videoEl');
    const select = document.getElementById('cameraSelect');
    const shutterBtn = document.getElementById('shutterBtn');
    const switchBtn = document.getElementById('switchBtn');
    const flashEl = document.getElementById('flashEl');
    const statusEl = document.getElementById('vfStatus');

    let currentStream = null;
    let devicesList = [];
    let currentIndex = 0;

    function setStatus(msg, isErr) {{
        statusEl.textContent = msg;
        statusEl.className = isErr ? 'vf-status err' : 'vf-status';
    }}

    function stopStream() {{
        if (currentStream) {{
            currentStream.getTracks().forEach(t => t.stop());
            currentStream = null;
        }}
    }}

    async function refreshDeviceList(selectedId) {{
        const all = await navigator.mediaDevices.enumerateDevices();
        devicesList = all.filter(d => d.kind === 'videoinput');
        select.innerHTML = '';
        if (devicesList.length === 0) {{
            const opt = document.createElement('option');
            opt.textContent = '연결된 카메라가 없습니다';
            select.appendChild(opt);
            return;
        }}
        devicesList.forEach((dev, idx) => {{
            const opt = document.createElement('option');
            opt.value = dev.deviceId;
            opt.textContent = dev.label || ('카메라 장치 #' + (idx + 1));
            if (selectedId && dev.deviceId === selectedId) {{
                opt.selected = true;
                currentIndex = idx;
            }}
            select.appendChild(opt);
        }});
    }}

    async function startCamera(deviceId) {{
        stopStream();
        try {{
            const constraints = {{
                video: deviceId
                    ? {{ deviceId: {{ exact: deviceId }}, width: {{ ideal: 1920 }}, height: {{ ideal: 1080 }} }}
                    : {{ width: {{ ideal: 1920 }}, height: {{ ideal: 1080 }}, facingMode: 'environment' }},
                audio: false
            }};
            currentStream = await navigator.mediaDevices.getUserMedia(constraints);
            video.srcObject = currentStream;
            const activeTrack = currentStream.getVideoTracks()[0];
            const activeDeviceId = activeTrack?.getSettings()?.deviceId || deviceId || '';
            await refreshDeviceList(activeDeviceId);
            setStatus('✅ 카메라 연결 완료 (' + (activeTrack?.label || '기본 카메라') + ') — 촬영 버튼을 눌러주세요.', false);
        }} catch (err) {{
            setStatus('⚠️ 카메라를 열 수 없습니다: ' + err.message + ' (브라우저 카메라 권한 및 장치 연결을 확인해 주세요)', true);
        }}
    }}

    function findParentFileInput() {{
        const doc = window.parent.document;
        const uploaders = Array.from(doc.querySelectorAll('[data-testid="stFileUploader"]'));
        for (const box of uploaders) {{
            if ((box.innerText || '').includes(UPLOADER_HINT)) {{
                const inp = box.querySelector('input[type="file"]');
                if (inp) return inp;
            }}
        }}
        const allInputs = doc.querySelectorAll('[data-testid="stFileUploader"] input[type="file"]');
        return allInputs.length ? allInputs[allInputs.length - 1] : null;
    }}

    select.addEventListener('change', function() {{
        if (select.value) {{
            startCamera(select.value);
        }}
    }});

    switchBtn.addEventListener('click', function() {{
        if (devicesList.length <= 1) {{
            setStatus('ℹ️ 전환 가능한 추가 카메라가 감지되지 않았습니다. (무선 카메라 앱 실행 후 새로고침해 주세요)', false);
            return;
        }}
        currentIndex = (currentIndex + 1) % devicesList.length;
        const nextDev = devicesList[currentIndex];
        select.value = nextDev.deviceId;
        startCamera(nextDev.deviceId);
    }});

    shutterBtn.addEventListener('click', function() {{
        if (!video.videoWidth || !video.videoHeight) {{
            setStatus('⚠️ 카메라 영상이 아직 준비되지 않았습니다.', true);
            return;
        }}
        flashEl.classList.add('flash');
        setTimeout(() => flashEl.classList.remove('flash'), 120);

        const maxDim = 1280;
        let w = video.videoWidth, h = video.videoHeight;
        if (w > maxDim || h > maxDim) {{
            if (w >= h) {{ h = Math.round(h * maxDim / w); w = maxDim; }}
            else {{ w = Math.round(w * maxDim / h); h = maxDim; }}
        }}
        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        canvas.getContext('2d').drawImage(video, 0, 0, w, h);

        canvas.toBlob(function(blob) {{
            if (!blob) return;
            const now = new Date();
            const ts = now.toISOString().replace(/[-:T.Z]/g, '').slice(0, 14);
            const jpgFile = new window.parent.File([blob], 'pc_cam_' + ts + '.jpg', {{ type: 'image/jpeg' }});
            const target = findParentFileInput();
            if (target) {{
                const dt = new window.parent.DataTransfer();
                dt.items.add(jpgFile);
                target.files = dt.files;
                target.dispatchEvent(new window.parent.Event('change', {{ bubbles: true }}));
                setStatus('📸 찰칵! 촬영 완료 — 아래 미리보기와 저장 목록에 자동 추가되었습니다.', false);
            }} else {{
                setStatus('⚠️ 업로더 연결에 실패했습니다.', true);
            }}
        }}, 'image/jpeg', 0.86);
    }});

    window.addEventListener('beforeunload', stopStream);

    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {{
        startCamera(null);
    }} else {{
        setStatus('⚠️ 이 브라우저 또는 보안 환경(HTTPS 필요)에서는 카메라 API를 사용할 수 없습니다.', true);
    }}
}})();
</script>
</body>
</html>
"""
    components.html(html_code, height=620, scrolling=False)


def render_camera_and_gallery_widget(prefix: str) -> list[Any]:
    """프리미엄 현장 카메라(모바일 전체화면 + PC/무선 16:9 뷰파인더) & 갤러리 업로더 통합 UI."""
    st.markdown(
        '<div class="section-heading">📸 현장 증빙 사진 촬영 및 첨부 (선택)</div>',
        unsafe_allow_html=True,
    )

    uploader_label = "🖼️ 갤러리 사진 선택 (복수 선택 가능)"
    vf_key = f"{prefix}_vf_open"
    if vf_key not in st.session_state:
        st.session_state[vf_key] = False

    col_cam, col_gal = st.columns([1.05, 1.0], gap="medium")

    with col_cam:
        _render_mobile_camera_button(uploader_label)
        if not st.session_state[vf_key]:
            if st.button(
                "🖥️ PC · 무선 카메라 실시간 뷰파인더 열기",
                key=f"{prefix}_open_vf_btn",
                use_container_width=True,
            ):
                st.session_state[vf_key] = True
                st.rerun()
        else:
            if st.button(
                "❌ 뷰파인더 닫기",
                key=f"{prefix}_close_vf_btn_top",
                use_container_width=True,
            ):
                st.session_state[vf_key] = False
                st.rerun()

    with col_gal:
        st.markdown(
            """
            <div style="background:#FFFFFF; border:1.5px solid #E2E8F0; border-radius:16px;
                        padding:14px 16px 6px 16px; box-shadow:0 4px 14px rgba(15,23,42,0.05);
                        margin-bottom:6px;">
                <div style="font-size:15px; font-weight:800; color:#1E3A5F; margin-bottom:6px;">
                    🖼️ 갤러리 · 파일 사진 첨부 (촬영 사진 자동 합산)
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        uploaded_files = st.file_uploader(
            uploader_label,
            type=["jpg", "jpeg", "png", "webp"],
            accept_multiple_files=True,
            key=f"{prefix}_unified_photos",
            label_visibility="collapsed",
        )

    # 가로 전체를 시원하게 쓰는 와이드 16:9 PC · 무선 카메라 실시간 뷰파인더
    if st.session_state[vf_key]:
        _render_desktop_wide_viewfinder(uploader_label)
        if st.button(
            "❌ 뷰파인더 닫기",
            key=f"{prefix}_close_vf_btn_bottom",
            use_container_width=True,
        ):
            st.session_state[vf_key] = False
            st.rerun()

    # 데스크탑 무선 카메라 연결 가이드
    with st.expander("💡 데스크탑에서 스마트폰/무선 카메라 연결하는 방법"):
        st.markdown(
            """
            1. **Windows 11 기본 기능 (`휴대폰과 연결`)** *(추천·무료)*
               - PC 설정 → `Bluetooth 및 장치` → `모바일 장치` → **연결된 카메라로 사용** 켜기
               - 별도 앱 없이 갤럭시/안드로이드 스마트폰이 PC 무선 카메라 목록에 자동 표시됩니다.
            2. **Iriun Webcam / DroidCam (Wi-Fi 무선 웹캠)** *(아이폰·안드로이드 모두 지원)*
               - PC와 스마트폰에 같은 앱을 설치하고 **동일한 Wi-Fi**에 연결하면 즉시 무선 카메라로 잡힙니다.
            3. **USB 웹캠 / Wi-Fi·블루투스 카메라**
               - PC에 연결한 뒤 위 **[🖥️ PC · 무선 카메라 실시간 뷰파인더 열기]**를 누르면 상단 드롭다운에서 장치를 선택·전환할 수 있습니다.
            """
        )

    # 첨부된 사진 즉시 썸네일 미리보기
    photos = list(uploaded_files) if uploaded_files else []
    if photos:
        st.markdown(
            f"**📸 첨부된 현장 사진 ({len(photos)}장)** — 저장 시 자동 압축 보관 및 A4 사진대지에 자동 출력됩니다."
        )
        cols = st.columns(min(len(photos), 3))
        for idx, photo_file in enumerate(photos):
            with cols[idx % len(cols)]:
                st.image(photo_file, caption=photo_file.name, use_container_width=True)

    return photos


def render_clipboard_copy_button(
    text_to_copy: str,
    button_label: str = "📋 기존 전산(케어포·이지케어·롱텀) 붙여넣기용 복사",
    accent: str = "indigo",
) -> None:
    """원클릭 클립보드 복사 버튼 (HTTPS Clipboard API + 구형/iframe execCommand 자동 폴백)."""
    safe_text = json.dumps(text_to_copy or "", ensure_ascii=False)
    safe_label = json.dumps(button_label, ensure_ascii=False)
    bg_grad = (
        "linear-gradient(135deg, #312E81 0%, #0F766E 100%)"
        if accent == "indigo"
        else "linear-gradient(135deg, #1E3A5F 0%, #0F766E 100%)"
    )

    html_code = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
        font-family: 'Pretendard', 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif;
        background: transparent;
        padding: 2px;
        overflow: hidden;
    }}
    .copy-btn {{
        width: 100%;
        min-height: 48px;
        padding: 11px 16px;
        border: none;
        border-radius: 12px;
        background: {bg_grad};
        color: #FFFFFF;
        font-size: 15px;
        font-weight: 800;
        cursor: pointer;
        box-shadow: 0 4px 12px rgba(30, 58, 95, 0.22);
        transition: transform 0.12s ease, filter 0.15s ease;
    }}
    .copy-btn:hover {{
        filter: brightness(1.06);
        transform: translateY(-1px);
    }}
    .copy-btn.done {{
        background: linear-gradient(135deg, #059669 0%, #10B981 100%);
    }}
    .copy-btn.empty {{
        background: #94A3B8;
        cursor: not-allowed;
    }}
</style>
</head>
<body>
<button id="copyBtn" class="copy-btn" type="button"></button>
<script>
(function() {{
    const TEXT = {safe_text};
    const LABEL = {safe_label};
    const btn = document.getElementById('copyBtn');
    btn.textContent = LABEL;

    if (!TEXT.trim()) {{
        btn.classList.add('empty');
    }}

    function fallbackCopy(str) {{
        const ta = document.createElement('textarea');
        ta.value = str;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.focus();
        ta.select();
        let ok = false;
        try {{ ok = document.execCommand('copy'); }} catch (e) {{}}
        document.body.removeChild(ta);
        return ok;
    }}

    btn.addEventListener('click', async function() {{
        if (!TEXT.trim()) {{
            btn.textContent = '⚠️ 복사할 문장이 없습니다. 먼저 내용을 입력하거나 AI 변환을 눌러주세요.';
            setTimeout(() => {{ btn.textContent = LABEL; }}, 2200);
            return;
        }}
        let copied = false;
        try {{
            if (navigator.clipboard && navigator.clipboard.writeText) {{
                await navigator.clipboard.writeText(TEXT);
                copied = true;
            }}
        }} catch (e) {{}}
        if (!copied) {{
            copied = fallbackCopy(TEXT);
        }}
        if (copied) {{
            btn.classList.add('done');
            btn.textContent = '✅ 클립보드 복사 완료! Ctrl+V(붙여넣기)로 바로 사용하세요';
            setTimeout(() => {{
                btn.classList.remove('done');
                btn.textContent = LABEL;
            }}, 2400);
        }} else {{
            btn.textContent = '⚠️ 자동 복사가 차단되었습니다. 위 텍스트를 직접 선택해 복사해 주세요.';
            setTimeout(() => {{ btn.textContent = LABEL; }}, 2600);
        }}
    }});
}})();
</script>
</body>
</html>
"""
    components.html(html_code, height=58, scrolling=False)

