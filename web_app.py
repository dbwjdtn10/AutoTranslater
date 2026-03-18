"""AutoTranslater - Streamlit 웹 데모
====================================
브라우저에서 파일 업로드 또는 텍스트 입력으로 번역을 체험할 수 있습니다.

실행: streamlit run web_app.py
"""

import os
import tempfile

import streamlit as st

import config
import database
from file_handler import extract_text, create_translated_file
from translator_engine import translate_long_text
from main import calculate_cost

SUPPORTED_EXTENSIONS = ["txt", "docx", "pdf", "xlsx", "pptx", "html"]


def init():
    """앱 초기화."""
    database.init_db()
    st.set_page_config(page_title="AutoTranslater", page_icon="🌐", layout="wide")


def render_sidebar():
    """사이드바: 통계 및 설정 정보."""
    with st.sidebar:
        st.header("번역 통계")

        stats = database.get_all_stats()
        cache = database.get_cache_stats()

        st.metric("총 번역 건수", f"{stats['total_count']}건")
        st.metric("총 번역 글자", f"{stats['total_chars']:,}자")
        st.metric("총 API 비용", f"${stats['total_cost']:.4f}")
        st.metric("캐시 항목", f"{cache['entries']}개")

        st.divider()
        st.caption(f"모델: {config.MODEL}")
        st.caption(f"청크 크기: {config.CHUNK_SIZE:,}자")


def render_file_tab():
    """파일 업로드 번역 탭."""
    uploaded = st.file_uploader(
        "번역할 파일을 업로드하세요",
        type=SUPPORTED_EXTENSIONS,
        accept_multiple_files=True,
    )

    if uploaded and st.button("번역 시작", key="file_btn", type="primary"):
        for file in uploaded:
            with st.spinner(f"{file.name} 번역 중..."):
                try:
                    text = extract_text(file.name, file.read())
                    if not text.strip():
                        st.error(f"{file.name}: 텍스트를 추출할 수 없습니다.")
                        continue

                    result = translate_long_text(text)
                    cost = calculate_cost(result["input_tokens"], result["output_tokens"])

                    # 결과 파일 생성
                    with tempfile.TemporaryDirectory() as tmpdir:
                        output_path = create_translated_file(
                            file.name, result["translated_text"], tmpdir
                        )
                        with open(output_path, "rb") as f:
                            output_data = f.read()
                        output_name = os.path.basename(output_path)

                    # 결과 표시
                    st.success(
                        f"{file.name} 번역 완료 "
                        f"({result['source_lang']}→{result['target_lang']}, "
                        f"{len(text):,}자, ${cost:.4f})"
                    )

                    col1, col2 = st.columns(2)
                    with col1:
                        st.download_button(
                            f"{output_name} 다운로드",
                            data=output_data,
                            file_name=output_name,
                            key=f"dl_{file.name}",
                        )
                    with col2:
                        with st.expander("번역 결과 미리보기"):
                            st.text(result["translated_text"][:2000])

                except Exception as e:
                    st.error(f"{file.name} 번역 실패: {e}")


def render_text_tab():
    """텍스트 직접 입력 번역 탭."""
    text = st.text_area(
        "번역할 텍스트를 입력하세요",
        height=200,
        placeholder="한국어 또는 영어 텍스트를 입력하면 자동으로 언어를 감지하여 번역합니다.",
    )

    if text and st.button("번역 시작", key="text_btn", type="primary"):
        with st.spinner("번역 중..."):
            try:
                result = translate_long_text(text)
                cost = calculate_cost(result["input_tokens"], result["output_tokens"])

                st.success(
                    f"번역 완료! "
                    f"({result['source_lang']}→{result['target_lang']}, "
                    f"{len(text):,}자, ${cost:.4f})"
                )

                st.subheader("번역 결과")
                st.text_area(
                    "결과",
                    value=result["translated_text"],
                    height=200,
                    label_visibility="collapsed",
                )

                col1, col2, col3 = st.columns(3)
                col1.metric("입력 토큰", f"{result['input_tokens']:,}")
                col2.metric("출력 토큰", f"{result['output_tokens']:,}")
                col3.metric("예상 비용", f"${cost:.4f}")

            except Exception as e:
                st.error(f"번역 실패: {e}")


def app():
    """메인 앱."""
    init()

    st.title("AutoTranslater")
    st.caption("Claude API 기반 자동 번역 도구 | 한국어 ↔ 영어")

    render_sidebar()

    tab_file, tab_text = st.tabs(["파일 번역", "텍스트 번역"])

    with tab_file:
        render_file_tab()

    with tab_text:
        render_text_tab()


if __name__ == "__main__":
    app()
