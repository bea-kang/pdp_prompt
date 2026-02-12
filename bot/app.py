import streamlit as st
import streamlit.components.v1 as components
import uuid
import re
import csv
import io
from datetime import datetime
from dotenv import load_dotenv
import os

from api import (
    call_claude_with_image, call_claude_with_images, call_claude_text_only,
    call_openai_with_image, call_openai_with_images, call_openai_text_only,
    encode_image_bytes
)
from database import (
    save_prompt_version,
    get_all_prompt_versions,
    get_prompt_version,
    delete_prompt_version,
)
from scraper import extract_images_from_url, download_image, download_images_parallel, get_image_filename

# 환경변수 로드
load_dotenv()

# 페이지 설정
st.set_page_config(
    page_title="Prompt Tester",
    page_icon="◯",
    layout="wide",
)

# 애플 스타일 CSS
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');

    * {
        font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Inter', sans-serif;
    }

    .stApp {
        background-color: #fafafa;
    }

    h1 {
        font-weight: 600 !important;
        color: #1d1d1f !important;
        letter-spacing: -0.02em !important;
    }

    h2, h3, .stSubheader {
        font-weight: 500 !important;
        color: #1d1d1f !important;
        letter-spacing: -0.01em !important;
    }

    .stButton > button {
        background-color: #1d1d1f !important;
        color: white !important;
        border: none !important;
        border-radius: 8px !important;
        font-weight: 500 !important;
        padding: 0.5rem 1rem !important;
        transition: all 0.2s ease !important;
    }

    .stButton > button:hover {
        background-color: #424245 !important;
        transform: scale(1.01);
    }

    .stTextArea textarea {
        border: 1px solid #d2d2d7 !important;
        border-radius: 8px !important;
        font-size: 14px !important;
    }

    .stTextArea textarea:focus {
        border-color: #1d1d1f !important;
        box-shadow: none !important;
    }

    .stTextInput input {
        border: 1px solid #d2d2d7 !important;
        border-radius: 8px !important;
    }

    .stSelectbox > div > div {
        border-radius: 8px !important;
    }

    .stExpander {
        border: 1px solid #e8e8ed !important;
        border-radius: 12px !important;
        background-color: white !important;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 0px;
        background-color: #f5f5f7;
        border-radius: 8px;
        padding: 4px;
    }

    .stTabs [data-baseweb="tab"] {
        border-radius: 6px;
        color: #86868b;
        font-weight: 500;
    }

    .stTabs [aria-selected="true"] {
        background-color: white !important;
        color: #1d1d1f !important;
    }

    .stDivider {
        border-color: #e8e8ed !important;
    }

    .stAlert {
        border-radius: 8px !important;
    }

    section[data-testid="stSidebar"] {
        background-color: #ffffff;
        border-right: 1px solid #e8e8ed;
    }
</style>
""", unsafe_allow_html=True)

st.title("Prompt Tester")
st.caption("이미지 분석 프롬프트 테스트 도구")

# 세션 상태 초기화
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "images" not in st.session_state:
    st.session_state.images = []
if "selected_images" not in st.session_state:
    st.session_state.selected_images = []
if "step1_result" not in st.session_state:
    st.session_state.step1_result = None
if "step2_en_result" not in st.session_state:
    st.session_state.step2_en_result = None
if "step3_fr_result" not in st.session_state:
    st.session_state.step3_fr_result = None
if "step4_html_result" not in st.session_state:
    st.session_state.step4_html_result = None
# OpenAI 결과 저장용
if "step1_result_openai" not in st.session_state:
    st.session_state.step1_result_openai = None
if "step2_en_result_openai" not in st.session_state:
    st.session_state.step2_en_result_openai = None
if "step3_fr_result_openai" not in st.session_state:
    st.session_state.step3_fr_result_openai = None
if "step4_html_result_openai" not in st.session_state:
    st.session_state.step4_html_result_openai = None
if "history" not in st.session_state:
    st.session_state.history = []
if "product_url" not in st.session_state:
    st.session_state.product_url = ""
if "applied_version_id" not in st.session_state:
    st.session_state.applied_version_id = None
    st.session_state.auto_apply_done = False

# API 키 확인
anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
openai_api_key = os.getenv("OPENAI_API_KEY")

if not anthropic_api_key:
    anthropic_api_key = st.sidebar.text_input("Anthropic API Key", type="password")
if not openai_api_key:
    openai_api_key = st.sidebar.text_input("OpenAI API Key", type="password")

if not anthropic_api_key and not openai_api_key:
    st.warning("API 키를 입력해주세요 (사이드바 또는 .env 파일)")
    st.stop()

# 기존 호환성
api_key = anthropic_api_key

# 사이드바 스타일
st.sidebar.markdown("""
<style>
    section[data-testid="stSidebar"] .stButton > button {
        background-color: transparent !important;
        color: #424245 !important;
        border: 1px solid #d2d2d7 !important;
        border-radius: 6px !important;
        padding: 2px 8px !important;
        font-size: 12px !important;
        font-weight: 400 !important;
        min-height: 0 !important;
        height: 26px !important;
        line-height: 1 !important;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        background-color: #f5f5f7 !important;
        border-color: #86868b !important;
    }
    section[data-testid="stSidebar"] .stButton > button:disabled {
        background-color: #1d1d1f !important;
        color: white !important;
        border: none !important;
        opacity: 1 !important;
    }
    section[data-testid="stSidebar"] .stTextInput input {
        font-size: 13px !important;
        padding: 4px 8px !important;
        height: 26px !important;
    }
</style>
""", unsafe_allow_html=True)

# 사이드바: 프롬프트 버전 관리
st.sidebar.markdown("### Versions")

# 저장된 버전 불러오기
versions = get_all_prompt_versions()

# 버전 이름에서 숫자 추출하여 정렬 (v1.0, v2.0 등)
def extract_version_number(name):
    match = re.search(r'[\d.]+', name)
    if match:
        try:
            return float(match.group())
        except:
            return 0
    return 0

# Step 1 결과에서 상품명 추출
def extract_product_name(step1_result):
    if not step1_result:
        return ""
    # "상품명:" 또는 "- 상품명:" 패턴 찾기
    patterns = [
        r'상품명[:\s]*([^\n]+)',
        r'-\s*상품명[:\s]*([^\n]+)',
        r'\*\*상품명\*\*[:\s]*([^\n]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, step1_result)
        if match:
            return match.group(1).strip()
    return ""

# CSV 데이터 생성
def generate_csv_data(product_url, product_name, raw_korean, english, francais):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['product_link', 'product_name', 'raw_korean', 'english', 'francais'])
    writer.writerow([product_url, product_name, raw_korean, english, francais])
    return output.getvalue()

# 첫 진입 시 가장 최신 저장된 버전 자동 적용 (created_at 기준)
# versions는 이미 created_at DESC로 정렬되어 있음
if versions and not st.session_state.get('auto_apply_done', False):
    latest_version = versions[0]  # created_at 기준 최신
    version_data = get_prompt_version(latest_version['id'])
    if version_data:
        st.session_state.step1_prompt_input = version_data.get("step1", version_data.get("content", ""))
        st.session_state.step2_en_prompt_input = version_data.get("step2_en", "")
        st.session_state.step3_fr_prompt_input = version_data.get("step3_fr", "")
        st.session_state.step4_html_prompt_input = version_data.get("step4_html", "")
        st.session_state.applied_version_id = latest_version['id']
        st.session_state.auto_apply_done = True

# 사이드바 표시용: 버전 번호 기준 내림차순 정렬
versions_display = sorted(versions, key=lambda x: extract_version_number(x['name']), reverse=True)

if versions_display:
    for v in versions_display:
        is_applied = (st.session_state.applied_version_id == v['id'])
        col_name, col_btn = st.sidebar.columns([4, 1])
        with col_name:
            if is_applied:
                st.markdown(f"<span style='font-size:13px; font-weight:500;'>{v['name']}</span>", unsafe_allow_html=True)
            else:
                st.markdown(f"<span style='font-size:13px; color:#86868b;'>{v['name']}</span>", unsafe_allow_html=True)
        with col_btn:
            if is_applied:
                st.button("적용됨", key=f"load_{v['id']}", disabled=True)
            else:
                if st.button("적용", key=f"load_{v['id']}"):
                    version_data = get_prompt_version(v['id'])
                    if version_data:
                        st.session_state.step1_prompt_input = version_data.get("step1", version_data.get("content", ""))
                        st.session_state.step2_en_prompt_input = version_data.get("step2_en", "")
                        st.session_state.step3_fr_prompt_input = version_data.get("step3_fr", "")
                        st.session_state.step4_html_prompt_input = version_data.get("step4_html", "")
                        st.session_state.applied_version_id = v['id']
                        st.rerun()
if not versions_display:
    st.sidebar.caption("저장된 버전 없음")

# 새 버전 저장
st.sidebar.divider()
st.sidebar.markdown("**새 버전 저장**")
new_version_name = st.sidebar.text_input("버전 이름", placeholder="v1.0", key="new_version_name", label_visibility="collapsed")
if st.sidebar.button("현재 프롬프트 저장", use_container_width=True) and new_version_name:
    step1_prompt = st.session_state.get("step1_prompt_input", "")
    step2_en_prompt = st.session_state.get("step2_en_prompt_input", "")
    step3_fr_prompt = st.session_state.get("step3_fr_prompt_input", "")
    step4_html_prompt = st.session_state.get("step4_html_prompt_input", "")
    if step1_prompt:
        save_prompt_version(new_version_name, step1_prompt, step2_en_prompt, step3_fr_prompt, step4_html_prompt)
        st.sidebar.success(f"'{new_version_name}' 저장됨")
        st.rerun()

# 메인 영역: 2열 레이아웃
col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("이미지")

    # 탭: URL 입력 / 파일 업로드 (URL이 기본)
    tab_url, tab_upload = st.tabs(["URL 추출", "파일 업로드"])

    with tab_upload:
        uploaded_files = st.file_uploader(
            "이미지를 업로드하세요 (여러 개 가능)",
            type=["jpg", "jpeg", "png", "gif", "webp"],
            accept_multiple_files=True,
            key="image_uploader",
            label_visibility="collapsed"
        )

        if uploaded_files:
            for uf in uploaded_files:
                existing_names = [img["name"] for img in st.session_state.images]
                if uf.name not in existing_names:
                    st.session_state.images.append({
                        "data": uf.getvalue(),
                        "name": uf.name,
                        "url": None
                    })

    with tab_url:
        url_input = st.text_input(
            "상품 URL",
            placeholder="https://zigzag.kr/catalog/products/...",
            label_visibility="collapsed"
        )

        if st.button("상세 이미지 추출", use_container_width=True) and url_input:
            st.session_state.product_url = url_input
            with st.spinner("이미지 추출 중..."):
                result = extract_images_from_url(url_input)

                if result["error"]:
                    st.error(result["error"])
                else:
                    # 기존 이미지 초기화
                    for idx in range(len(st.session_state.images)):
                        if f"chk_{idx}" in st.session_state:
                            del st.session_state[f"chk_{idx}"]
                    st.session_state.images = []
                    st.session_state.selected_images = []
                    # 새 URL = 새 세션: step 결과 및 히스토리 초기화
                    st.session_state.step1_result = None
                    st.session_state.step2_en_result = None
                    st.session_state.step3_fr_result = None
                    st.session_state.step4_html_result = None
                    st.session_state.history = []

                    images_to_add = result.get("detail_images", [])

                    if not images_to_add:
                        st.warning("상세 이미지를 찾을 수 없습니다")
                    else:
                        if result["title"]:
                            st.caption(result["title"])

                        # 병렬 다운로드
                        downloaded = download_images_parallel(images_to_add)
                        success_count = 0
                        for item in downloaded:
                            if item["data"] and item["error"] is None:
                                st.session_state.images.append({
                                    "data": item["data"],
                                    "name": item["name"],
                                    "url": item["url"]
                                })
                                success_count += 1

                        st.success(f"이미지 {success_count}개 다운로드 완료")

                        # 자동 전체 선택
                        for idx in range(len(st.session_state.images)):
                            st.session_state[f"chk_{idx}"] = True
                        st.session_state.selected_images = list(range(len(st.session_state.images)))

                        st.rerun()

    # 이미지 갤러리
    if st.session_state.images:
        st.divider()

        col_clear, col_delete = st.columns(2)
        with col_clear:
            if st.button("전체 해제", use_container_width=True, key="clear_all"):
                for idx in range(len(st.session_state.images)):
                    st.session_state[f"chk_{idx}"] = False
                st.session_state.selected_images = []
                st.rerun()
        with col_delete:
            if st.button("삭제", use_container_width=True, key="delete_all"):
                for idx in range(len(st.session_state.images)):
                    if f"chk_{idx}" in st.session_state:
                        del st.session_state[f"chk_{idx}"]
                st.session_state.images = []
                st.session_state.selected_images = []
                st.rerun()

        st.markdown(f"**{len(st.session_state.images)}개 이미지**")

        with st.container(height=200):
            cols = st.columns(4)
            for idx, img in enumerate(st.session_state.images):
                with cols[idx % 4]:
                    if f"chk_{idx}" not in st.session_state:
                        st.session_state[f"chk_{idx}"] = False

                    st.image(img["data"], use_container_width=True)

                    checked = st.checkbox(f"{idx + 1}", key=f"chk_{idx}")

                    if checked and idx not in st.session_state.selected_images:
                        st.session_state.selected_images.append(idx)
                    elif not checked and idx in st.session_state.selected_images:
                        st.session_state.selected_images.remove(idx)

    # Step 1: 분석 프롬프트
    st.divider()
    st.subheader("Step 1: 분석")

    default_step1 = """이 상품 이미지를 분석하고 다음 정보를 추출해주세요:

- 상품명
- 상품 설명
- 상품 구성 성분
- 사용 방법

구조화된 형태로 정리해주세요."""

    step1_prompt = st.text_area(
        "분석 프롬프트",
        value=st.session_state.get("step1_prompt_input", default_step1),
        height=120,
        key="step1_prompt_input",
        label_visibility="collapsed"
    )

    selected_count = len(st.session_state.selected_images)
    if selected_count > 0:
        st.caption(f"{selected_count}개 이미지 선택됨")

    step1_button = st.button("Step 1 실행", type="primary", use_container_width=True)

    # Step 2: EN 번역 프롬프트
    st.divider()
    st.subheader("Step 2: EN 번역")

    step2_en_prompt = st.text_area(
        "EN 번역 프롬프트",
        value=st.session_state.get("step2_en_prompt_input", ""),
        height=100,
        key="step2_en_prompt_input",
        placeholder="영어 번역 프롬프트를 입력하세요...",
        label_visibility="collapsed"
    )

    step2_en_disabled = st.session_state.step1_result is None
    step2_en_button = st.button(
        "Step 2 실행 (EN)",
        type="primary",
        use_container_width=True,
        disabled=step2_en_disabled
    )
    if step2_en_disabled:
        st.caption("Step 1을 먼저 실행하세요")

    # Step 3: FR 번역 프롬프트
    st.divider()
    st.subheader("Step 3: FR 번역")

    step3_fr_prompt = st.text_area(
        "FR 번역 프롬프트",
        value=st.session_state.get("step3_fr_prompt_input", ""),
        height=100,
        key="step3_fr_prompt_input",
        placeholder="프랑스어 번역 프롬프트를 입력하세요...",
        label_visibility="collapsed"
    )

    step3_fr_disabled = st.session_state.step1_result is None
    step3_fr_button = st.button(
        "Step 3 실행 (FR)",
        type="primary",
        use_container_width=True,
        disabled=step3_fr_disabled
    )
    if step3_fr_disabled:
        st.caption("Step 1을 먼저 실행하세요")

    # Step 4: HTML 변환
    st.divider()
    st.subheader("Step 4: HTML 변환")

    default_step4 = """다음 상품 설명 텍스트를 HTML로 변환해주세요.

=== 사용 가능한 태그 ===
- <h3>: 섹션 제목 (상품 설명, 사용법, 성분 등)
- <p>: 일반 문단 텍스트
- <strong>: 강조가 필요한 텍스트 (수치, 핵심 키워드)

=== 변환 규칙 ===
1. 섹션 제목 → <h3>태그 사용
2. 본문 내용 → <p>태그로 감싸기
3. 중요 수치나 핵심 키워드 → <strong>태그로 강조
4. 불릿 포인트(-, •) → <p>태그 내 텍스트로 변환
5. 위 태그 외 다른 HTML 태그는 사용하지 마세요

=== 출력 형식 ===
HTML 코드만 출력하세요. 설명이나 마크다운 코드블록 없이 순수 HTML만 출력합니다."""

    step4_html_prompt = st.text_area(
        "HTML 변환 프롬프트",
        value=st.session_state.get("step4_html_prompt_input", default_step4),
        height=120,
        key="step4_html_prompt_input",
        label_visibility="collapsed"
    )

    step4_disabled = st.session_state.step2_en_result is None and st.session_state.step3_fr_result is None
    step4_button = st.button(
        "Step 4 실행",
        type="primary",
        use_container_width=True,
        disabled=step4_disabled
    )
    if step4_disabled:
        st.caption("Step 2 또는 Step 3을 먼저 실행하세요")

with col2:
    st.subheader("결과")

    # Step 1 실행 (Claude + OpenAI 동시)
    if step1_button:
        if not st.session_state.selected_images:
            st.error("이미지를 선택해주세요")
        else:
            with st.spinner("Step 1 처리 중... (Claude + OpenAI)"):
                try:
                    selected_imgs = [
                        st.session_state.images[i]
                        for i in st.session_state.selected_images
                    ]

                    encoded_images = []
                    is_multi = len(selected_imgs) > 1  # 다중 이미지 여부
                    for img in selected_imgs:
                        image_data, media_type = encode_image_bytes(
                            img["data"],
                            img["name"],
                            is_multi_image=is_multi  # 다중 이미지면 2000px 제한 적용
                        )
                        encoded_images.append({
                            "data": image_data,
                            "media_type": media_type
                        })

                    # Claude 호출
                    claude_result = None
                    if anthropic_api_key:
                        try:
                            if len(encoded_images) == 1:
                                claude_result = call_claude_with_image(
                                    api_key=anthropic_api_key,
                                    prompt=step1_prompt,
                                    image_data=encoded_images[0]["data"],
                                    media_type=encoded_images[0]["media_type"]
                                )
                            else:
                                claude_result = call_claude_with_images(
                                    api_key=anthropic_api_key,
                                    prompt=step1_prompt,
                                    images=encoded_images
                                )
                        except Exception as e:
                            claude_result = f"[Claude 오류] {str(e)}"

                    # OpenAI 호출
                    openai_result = None
                    if openai_api_key:
                        try:
                            if len(encoded_images) == 1:
                                openai_result = call_openai_with_image(
                                    api_key=openai_api_key,
                                    prompt=step1_prompt,
                                    image_data=encoded_images[0]["data"],
                                    media_type=encoded_images[0]["media_type"]
                                )
                            else:
                                openai_result = call_openai_with_images(
                                    api_key=openai_api_key,
                                    prompt=step1_prompt,
                                    images=encoded_images
                                )
                        except Exception as e:
                            openai_result = f"[OpenAI 오류] {str(e)}"

                    st.session_state.step1_result = claude_result
                    st.session_state.step1_result_openai = openai_result
                    st.session_state.step2_en_result = None
                    st.session_state.step3_fr_result = None
                    st.session_state.step4_html_result = None
                    st.session_state.step2_en_result_openai = None
                    st.session_state.step3_fr_result_openai = None
                    st.session_state.step4_html_result_openai = None
                    st.session_state.history.insert(0, {
                        "step": 1,
                        "prompt": step1_prompt,
                        "result": f"[Claude]\n{claude_result}\n\n[OpenAI]\n{openai_result}",
                        "timestamp": datetime.now().strftime("%H:%M:%S"),
                        "image_count": len(selected_imgs)
                    })

                    st.rerun()

                except Exception as e:
                    st.error(f"오류: {str(e)}")

    # Step 2 EN 번역 실행 (Claude + OpenAI 동시)
    if step2_en_button and st.session_state.step1_result:
        with st.spinner("Step 2 (EN) 처리 중... (Claude + OpenAI)"):
            try:
                # Claude용 프롬프트
                combined_prompt_claude = f"""다음은 상품 분석 결과입니다:

{st.session_state.step1_result}

---

{step2_en_prompt}"""

                # OpenAI용 프롬프트 (OpenAI Step1 결과 사용)
                combined_prompt_openai = f"""다음은 상품 분석 결과입니다:

{st.session_state.step1_result_openai or st.session_state.step1_result}

---

{step2_en_prompt}"""

                claude_result = None
                openai_result = None

                if anthropic_api_key:
                    try:
                        claude_result = call_claude_text_only(
                            api_key=anthropic_api_key,
                            prompt=combined_prompt_claude
                        )
                    except Exception as e:
                        claude_result = f"[Claude 오류] {str(e)}"

                if openai_api_key:
                    try:
                        openai_result = call_openai_text_only(
                            api_key=openai_api_key,
                            prompt=combined_prompt_openai
                        )
                    except Exception as e:
                        openai_result = f"[OpenAI 오류] {str(e)}"

                st.session_state.step2_en_result = claude_result
                st.session_state.step2_en_result_openai = openai_result
                st.session_state.step4_html_result = None
                st.session_state.step4_html_result_openai = None
                st.session_state.history.insert(0, {
                    "step": "2 (EN)",
                    "prompt": step2_en_prompt,
                    "result": f"[Claude]\n{claude_result}\n\n[OpenAI]\n{openai_result}",
                    "timestamp": datetime.now().strftime("%H:%M:%S")
                })

                st.rerun()

            except Exception as e:
                st.error(f"오류: {str(e)}")

    # Step 3 FR 번역 실행 (Claude + OpenAI 동시)
    if step3_fr_button and st.session_state.step1_result:
        with st.spinner("Step 3 (FR) 처리 중... (Claude + OpenAI)"):
            try:
                # Claude용 프롬프트
                combined_prompt_claude = f"""다음은 상품 분석 결과입니다:

{st.session_state.step1_result}

---

{step3_fr_prompt}"""

                # OpenAI용 프롬프트
                combined_prompt_openai = f"""다음은 상품 분석 결과입니다:

{st.session_state.step1_result_openai or st.session_state.step1_result}

---

{step3_fr_prompt}"""

                claude_result = None
                openai_result = None

                if anthropic_api_key:
                    try:
                        claude_result = call_claude_text_only(
                            api_key=anthropic_api_key,
                            prompt=combined_prompt_claude
                        )
                    except Exception as e:
                        claude_result = f"[Claude 오류] {str(e)}"

                if openai_api_key:
                    try:
                        openai_result = call_openai_text_only(
                            api_key=openai_api_key,
                            prompt=combined_prompt_openai
                        )
                    except Exception as e:
                        openai_result = f"[OpenAI 오류] {str(e)}"

                st.session_state.step3_fr_result = claude_result
                st.session_state.step3_fr_result_openai = openai_result
                st.session_state.step4_html_result = None
                st.session_state.step4_html_result_openai = None
                st.session_state.history.insert(0, {
                    "step": "3 (FR)",
                    "prompt": step3_fr_prompt,
                    "result": f"[Claude]\n{claude_result}\n\n[OpenAI]\n{openai_result}",
                    "timestamp": datetime.now().strftime("%H:%M:%S")
                })

                st.rerun()

            except Exception as e:
                st.error(f"오류: {str(e)}")

    # Step 4 HTML 변환 실행
    if step4_button and (st.session_state.step2_en_result or st.session_state.step3_fr_result):
        with st.spinner("Step 4 처리 중..."):
            try:
                # EN/FR 결과 합쳐서 HTML 변환
                translation_text = ""
                if st.session_state.step2_en_result:
                    translation_text += f"**English:**\n{st.session_state.step2_en_result}\n\n"
                if st.session_state.step3_fr_result:
                    translation_text += f"**Français:**\n{st.session_state.step3_fr_result}"

                combined_prompt = f"""다음 번역된 상품 설명을 HTML로 변환해주세요:

{translation_text}

---

{step4_html_prompt}"""

                result = call_claude_text_only(
                    api_key=api_key,
                    prompt=combined_prompt
                )

                st.session_state.step4_html_result = result
                st.session_state.history.insert(0, {
                    "step": 4,
                    "prompt": step4_html_prompt,
                    "result": result,
                    "timestamp": datetime.now().strftime("%H:%M:%S")
                })

                st.rerun()

            except Exception as e:
                st.error(f"오류: {str(e)}")

    # 결과 표시
    if st.session_state.step1_result or st.session_state.step1_result_openai:
        # CSV 다운로드 버튼
        en_csv = st.session_state.step2_en_result or ""
        fr_csv = st.session_state.step3_fr_result or ""

        product_name = extract_product_name(st.session_state.step1_result or "")
        csv_data = generate_csv_data(
            product_url=st.session_state.get("product_url", ""),
            product_name=product_name,
            raw_korean=st.session_state.step1_result or "",
            english=en_csv,
            francais=fr_csv
        )

        st.download_button(
            label="CSV 다운로드",
            data=csv_data,
            file_name=f"product_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            use_container_width=True
        )

        # 탭 구성: Claude vs OpenAI 비교
        tab_step1, tab_step2, tab_step3, tab_raw = st.tabs(["Step1 비교", "Step2 EN 비교", "Step3 FR 비교", "Raw"])

        with tab_step1:
            st.markdown("### Step 1: 이미지 분석 결과 비교")
            col_claude, col_openai = st.columns(2)

            with col_claude:
                st.markdown("**Claude**")
                claude_content = st.session_state.step1_result or "(미실행)"
                st.markdown(f"""<div style='background:#fff; border:1px solid #e8e8ed; border-radius:8px; padding:12px; height:400px; overflow-y:auto; font-size:13px; line-height:1.6;'>
                    {claude_content.replace(chr(10), '<br>') if claude_content else ''}
                </div>""", unsafe_allow_html=True)

            with col_openai:
                st.markdown("**OpenAI (GPT-4o)**")
                openai_content = st.session_state.step1_result_openai or "(미실행)"
                st.markdown(f"""<div style='background:#fff; border:1px solid #e8e8ed; border-radius:8px; padding:12px; height:400px; overflow-y:auto; font-size:13px; line-height:1.6;'>
                    {openai_content.replace(chr(10), '<br>') if openai_content else ''}
                </div>""", unsafe_allow_html=True)

        with tab_step2:
            st.markdown("### Step 2: EN 번역 결과 비교")
            col_claude, col_openai = st.columns(2)

            with col_claude:
                st.markdown("**Claude**")
                claude_en = st.session_state.step2_en_result or "(미실행)"
                st.markdown(f"""<div style='background:#fff; border:1px solid #e8e8ed; border-radius:8px; padding:12px; height:400px; overflow-y:auto; font-size:13px; line-height:1.6;'>
                    {claude_en.replace(chr(10), '<br>') if claude_en else ''}
                </div>""", unsafe_allow_html=True)

            with col_openai:
                st.markdown("**OpenAI (GPT-4o)**")
                openai_en = st.session_state.step2_en_result_openai or "(미실행)"
                st.markdown(f"""<div style='background:#fff; border:1px solid #e8e8ed; border-radius:8px; padding:12px; height:400px; overflow-y:auto; font-size:13px; line-height:1.6;'>
                    {openai_en.replace(chr(10), '<br>') if openai_en else ''}
                </div>""", unsafe_allow_html=True)

        with tab_step3:
            st.markdown("### Step 3: FR 번역 결과 비교")
            col_claude, col_openai = st.columns(2)

            with col_claude:
                st.markdown("**Claude**")
                claude_fr = st.session_state.step3_fr_result or "(미실행)"
                st.markdown(f"""<div style='background:#fff; border:1px solid #e8e8ed; border-radius:8px; padding:12px; height:400px; overflow-y:auto; font-size:13px; line-height:1.6;'>
                    {claude_fr.replace(chr(10), '<br>') if claude_fr else ''}
                </div>""", unsafe_allow_html=True)

            with col_openai:
                st.markdown("**OpenAI (GPT-4o)**")
                openai_fr = st.session_state.step3_fr_result_openai or "(미실행)"
                st.markdown(f"""<div style='background:#fff; border:1px solid #e8e8ed; border-radius:8px; padding:12px; height:400px; overflow-y:auto; font-size:13px; line-height:1.6;'>
                    {openai_fr.replace(chr(10), '<br>') if openai_fr else ''}
                </div>""", unsafe_allow_html=True)

        with tab_raw:
            col_claude_raw, col_openai_raw = st.columns(2)

            with col_claude_raw:
                st.markdown("**Claude 결과**")
                if st.session_state.step1_result:
                    st.markdown("Step 1:")
                    st.code(st.session_state.step1_result, language=None)
                if st.session_state.step2_en_result:
                    st.markdown("Step 2 (EN):")
                    st.code(st.session_state.step2_en_result, language=None)
                if st.session_state.step3_fr_result:
                    st.markdown("Step 3 (FR):")
                    st.code(st.session_state.step3_fr_result, language=None)

            with col_openai_raw:
                st.markdown("**OpenAI 결과**")
                if st.session_state.step1_result_openai:
                    st.markdown("Step 1:")
                    st.code(st.session_state.step1_result_openai, language=None)
                if st.session_state.step2_en_result_openai:
                    st.markdown("Step 2 (EN):")
                    st.code(st.session_state.step2_en_result_openai, language=None)
                if st.session_state.step3_fr_result_openai:
                    st.markdown("Step 3 (FR):")
                    st.code(st.session_state.step3_fr_result_openai, language=None)

    # 히스토리
    if st.session_state.history and len(st.session_state.history) > 1:
        st.divider()
        with st.expander(f"히스토리 ({len(st.session_state.history) - 1}개)"):
            for i, h in enumerate(st.session_state.history[1:], 1):
                step_label = f"Step {h.get('step', 1)}"
                img_info = f" · {h['image_count']} img" if 'image_count' in h else ""
                st.caption(f"{step_label} · {h['timestamp']}{img_info}")
                st.code(h['result'][:200] + "..." if len(h['result']) > 200 else h['result'], language=None)

    if not st.session_state.step1_result and not st.session_state.step2_en_result and not st.session_state.step3_fr_result:
        st.info("이미지를 업로드하고 Step 1을 실행하세요")

# 하단: 세션 리셋
st.divider()
if st.button("새 세션", use_container_width=False):
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.images = []
    st.session_state.selected_images = []
    st.session_state.step1_result = None
    st.session_state.step2_en_result = None
    st.session_state.step3_fr_result = None
    st.session_state.step4_html_result = None
    st.session_state.step1_result_openai = None
    st.session_state.step2_en_result_openai = None
    st.session_state.step3_fr_result_openai = None
    st.session_state.step4_html_result_openai = None
    st.session_state.history = []
    st.rerun()
