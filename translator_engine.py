"""Claude API 번역 엔진 모듈 - 언어 감지, 청크 분할, 캐싱, 재시도 로직"""

import re
import time

import anthropic

import config
import database
from logger_setup import logger


def detect_language(text: str) -> str:
    """텍스트의 주요 언어를 감지합니다. langdetect 우선, 실패 시 휴리스틱."""
    try:
        from langdetect import detect

        lang = detect(text)
        return "ko" if lang == "ko" else "en"
    except Exception:
        korean_chars = sum(1 for c in text if "\uac00" <= c <= "\ud7a3")
        ratio = korean_chars / max(len(text), 1)
        return "ko" if ratio > 0.15 else "en"


def split_into_chunks(text: str, chunk_size: int) -> list:
    """텍스트를 문장 경계 기준으로 청크 분할합니다."""
    if len(text) <= chunk_size:
        return [text]

    sentence_end = re.compile(r"(?<=[.!?。\n])\s+")
    sentences = sentence_end.split(text)

    chunks = []
    current = ""

    for sentence in sentences:
        if not sentence.strip():
            continue

        if len(sentence) > chunk_size:
            if current.strip():
                chunks.append(current.strip())
                current = ""
            for para in sentence.split("\n"):
                if len(para) > chunk_size:
                    for i in range(0, len(para), chunk_size):
                        chunks.append(para[i : i + chunk_size])
                elif len(current) + len(para) + 1 > chunk_size and current:
                    chunks.append(current.strip())
                    current = para + "\n"
                else:
                    current += para + "\n"

        elif len(current) + len(sentence) + 1 > chunk_size and current:
            chunks.append(current.strip())
            current = sentence + " "
        else:
            current += sentence + " "

    if current.strip():
        chunks.append(current.strip())

    return chunks if chunks else [text]


def translate_text(
    text: str, source_lang: str = None, max_retries: int = 3, use_cache: bool = True
) -> dict:
    """Claude API를 사용하여 텍스트를 번역합니다. 캐시 + 재시도 로직."""
    if not source_lang:
        source_lang = detect_language(text)

    target_lang = "en" if source_lang == "ko" else "ko"

    # 캐시 확인
    if use_cache:
        cached = database.get_cached_translation(text, source_lang)
        if cached:
            logger.info("캐시 히트 → API 호출 건너뜀")
            return {
                "translated_text": cached["translated_text"],
                "source_lang": source_lang,
                "target_lang": cached["target_lang"],
                "input_tokens": 0,
                "output_tokens": 0,
                "tokens_used": 0,
                "cached": True,
            }

    lang_names = {"ko": "한국어", "en": "영어"}
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    system_prompt = f"""당신은 전문 번역가입니다.
{lang_names[source_lang]}를 {lang_names[target_lang]}로 정확하고 자연스럽게 번역해주세요.

규칙:
- 원문의 톤과 스타일을 유지하세요
- 전문 용어는 적절하게 번역하되, 필요시 괄호 안에 원문을 병기하세요
- 문단 구조를 유지하세요
- 번역문만 출력하세요 (설명이나 주석 없이)"""

    for attempt in range(1, max_retries + 1):
        try:
            response = client.messages.create(
                model=config.MODEL,
                max_tokens=config.MAX_TOKENS,
                system=system_prompt,
                messages=[{"role": "user", "content": text}],
            )

            translated = response.content[0].text
            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens

            # 캐시 저장
            if use_cache:
                database.cache_translation(
                    text, source_lang, target_lang, translated,
                    input_tokens, output_tokens,
                )

            return {
                "translated_text": translated,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "tokens_used": input_tokens + output_tokens,
                "cached": False,
            }

        except anthropic.RateLimitError:
            wait = 30 * attempt
            logger.warning(f"API 속도 제한. {wait}초 후 재시도... ({attempt}/{max_retries})")
            time.sleep(wait)

        except anthropic.APIConnectionError as e:
            wait = 10 * attempt
            logger.warning(f"API 연결 오류: {e}. {wait}초 후 재시도... ({attempt}/{max_retries})")
            time.sleep(wait)

        except anthropic.APIStatusError as e:
            if e.status_code >= 500:
                wait = 15 * attempt
                logger.warning(
                    f"API 서버 오류 ({e.status_code}). {wait}초 후 재시도... ({attempt}/{max_retries})"
                )
                time.sleep(wait)
            else:
                logger.error(f"API 오류 (재시도 불가): {e}")
                raise

    raise RuntimeError(f"번역 실패: {max_retries}회 재시도 후에도 실패")


def translate_long_text(text: str, source_lang: str = None) -> dict:
    """긴 텍스트를 청크로 나눠서 번역합니다."""
    chunk_size = config.CHUNK_SIZE

    if len(text) <= chunk_size:
        return translate_text(text, source_lang)

    if not source_lang:
        source_lang = detect_language(text)

    chunks = split_into_chunks(text, chunk_size)
    logger.info(f"청크 분할: {len(chunks)}개 ({len(text):,}자)")

    all_translated = []
    total_input = 0
    total_output = 0
    cache_hits = 0

    for i, chunk in enumerate(chunks):
        logger.info(f"청크 {i + 1}/{len(chunks)} 번역 중... ({len(chunk):,}자)")
        result = translate_text(chunk, source_lang)
        all_translated.append(result["translated_text"])
        total_input += result["input_tokens"]
        total_output += result["output_tokens"]
        if result.get("cached"):
            cache_hits += 1

    if cache_hits:
        logger.info(f"캐시 히트: {cache_hits}/{len(chunks)} 청크")

    return {
        "translated_text": "\n\n".join(all_translated),
        "source_lang": source_lang,
        "target_lang": "en" if source_lang == "ko" else "ko",
        "input_tokens": total_input,
        "output_tokens": total_output,
        "tokens_used": total_input + total_output,
    }
