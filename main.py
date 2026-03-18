"""AutoTranslater - AI 기반 자동 번역 도구
==========================================
Claude API를 활용한 다국어 문서 번역 CLI 도구입니다.

지원 파일 형식: .txt, .docx, .pdf, .xlsx, .pptx, .html
지원 언어: 한국어 ↔ 영어 (자동 감지)

사용법:
  python main.py translate <파일/폴더>       # 파일 또는 폴더 번역
  python main.py translate --text "텍스트"   # 직접 입력 번역
  python main.py status                     # 번역 통계
  python main.py history                    # 최근 번역 기록
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import config
import database
from logger_setup import logger
from file_handler import extract_text, create_translated_file
from translator_engine import translate_long_text

# 지원하는 파일 확장자
SUPPORTED_EXTENSIONS = {".txt", ".docx", ".pdf", ".xlsx", ".pptx", ".html"}


# ============================================================
# 플랜 판별
# ============================================================
def detect_plan(subject: str) -> tuple:
    """제목에서 플랜을 판별합니다. (플랜명, 최대글자수) 반환."""
    for plan_name, plan_info in config.PLANS.items():
        if plan_info["tag"] in subject:
            return plan_name, plan_info["max_chars"]
    if "[번역]" in subject:
        return "기본", config.PLANS["기본"]["max_chars"]
    return "기본", config.PLANS["기본"]["max_chars"]


# ============================================================
# 비용 계산
# ============================================================
def calculate_cost(input_tokens: int, output_tokens: int) -> float:
    """input/output 토큰 단가를 분리하여 비용을 계산합니다."""
    return round(
        input_tokens * config.COST_RATES["input"]
        + output_tokens * config.COST_RATES["output"],
        6,
    )


# ============================================================
# 사용자 쿼타 확인
# ============================================================
def check_user_quota(sender: str, chars: int) -> Optional[str]:
    """사용자 쿼타를 확인합니다. 초과 시 에러 메시지를 반환합니다."""
    if config.DAILY_CHAR_LIMIT > 0:
        daily = database.get_user_daily_usage(sender)
        if daily["chars_used"] + chars > config.DAILY_CHAR_LIMIT:
            remaining = max(0, config.DAILY_CHAR_LIMIT - daily["chars_used"])
            return (
                f"일일 사용량 한도를 초과합니다.\n"
                f"오늘 사용량: {daily['chars_used']:,}자 / "
                f"한도: {config.DAILY_CHAR_LIMIT:,}자\n"
                f"남은 한도: {remaining:,}자\n\n"
                f"내일 다시 이용해 주세요."
            )

    if config.MONTHLY_CHAR_LIMIT > 0:
        monthly = database.get_user_monthly_usage(sender)
        if monthly["chars_used"] + chars > config.MONTHLY_CHAR_LIMIT:
            remaining = max(0, config.MONTHLY_CHAR_LIMIT - monthly["chars_used"])
            return (
                f"월간 사용량 한도를 초과합니다.\n"
                f"이번 달 사용량: {monthly['chars_used']:,}자 / "
                f"한도: {config.MONTHLY_CHAR_LIMIT:,}자\n"
                f"남은 한도: {remaining:,}자\n\n"
                f"다음 달에 다시 이용해 주세요."
            )

    return None


# ============================================================
# 번역 기록
# ============================================================
def log_translation(filename: str, result: dict, plan_name: str, total_chars: int):
    """번역 기록을 SQLite에 저장합니다."""
    input_tokens = result.get("input_tokens", 0)
    output_tokens = result.get("output_tokens", 0)

    entry = {
        "timestamp": datetime.now().isoformat(),
        "sender": "local",
        "subject": filename,
        "plan": plan_name,
        "files": [filename],
        "source_lang": result.get("source_lang", ""),
        "target_lang": result.get("target_lang", ""),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "tokens_used": input_tokens + output_tokens,
        "estimated_cost_usd": calculate_cost(input_tokens, output_tokens),
        "total_chars": total_chars,
    }

    database.log_translation(entry)
    database.update_user_quota("local", total_chars)


# ============================================================
# 단일 파일 번역
# ============================================================
def translate_file(filepath: str, output_dir: str) -> dict:
    """파일 하나를 번역하고 결과를 저장합니다."""
    filepath = Path(filepath)

    if filepath.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"지원하지 않는 파일 형식: {filepath.suffix}")

    # 텍스트 추출
    with open(filepath, "rb") as f:
        file_data = f.read()

    text = extract_text(filepath.name, file_data)
    if not text.strip():
        raise ValueError(f"텍스트를 추출할 수 없습니다: {filepath.name}")

    total_chars = len(text)

    # 플랜 자동 판별 (글자 수 기반)
    if total_chars <= config.PLANS["기본"]["max_chars"]:
        plan_name = "기본"
    elif total_chars <= config.PLANS["문서"]["max_chars"]:
        plan_name = "문서"
    elif total_chars <= config.PLANS["대량"]["max_chars"]:
        plan_name = "대량"
    else:
        raise ValueError(
            f"파일이 너무 큽니다: {total_chars:,}자 "
            f"(최대 {config.PLANS['대량']['max_chars']:,}자)"
        )

    # 쿼타 확인
    quota_error = check_user_quota("local", total_chars)
    if quota_error:
        raise ValueError(quota_error)

    # 번역 실행
    logger.info(f"번역 시작: {filepath.name} ({total_chars:,}자, {plan_name} 플랜)")
    result = translate_long_text(text)

    # 결과 파일 생성
    os.makedirs(output_dir, exist_ok=True)
    output_path = create_translated_file(filepath.name, result["translated_text"], output_dir)

    # 기록 저장
    log_translation(filepath.name, result, plan_name, total_chars)

    return {
        "input_file": str(filepath),
        "output_file": output_path,
        "source_lang": result["source_lang"],
        "target_lang": result["target_lang"],
        "total_chars": total_chars,
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
        "cost_usd": calculate_cost(result["input_tokens"], result["output_tokens"]),
        "plan": plan_name,
    }


# ============================================================
# 텍스트 직접 번역
# ============================================================
def translate_text_input(text: str, output_dir: str) -> dict:
    """직접 입력한 텍스트를 번역합니다."""
    total_chars = len(text)

    # 쿼타 확인
    quota_error = check_user_quota("local", total_chars)
    if quota_error:
        raise ValueError(quota_error)

    logger.info(f"텍스트 번역 시작 ({total_chars:,}자)")
    result = translate_long_text(text)

    # 결과 파일 저장
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "translation_result.txt")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(result["translated_text"])

    log_translation("text_input", result, "기본", total_chars)

    return {
        "output_file": output_path,
        "translated_text": result["translated_text"],
        "source_lang": result["source_lang"],
        "target_lang": result["target_lang"],
        "total_chars": total_chars,
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
        "cost_usd": calculate_cost(result["input_tokens"], result["output_tokens"]),
    }


# ============================================================
# CLI: translate 명령
# ============================================================
def cmd_translate(args):
    """번역 명령을 처리합니다."""
    config.validate()
    database.init_db()

    output_dir = config.OUTPUT_DIR

    if args.text:
        # 텍스트 직접 번역
        result = translate_text_input(args.text, output_dir)
        print(f"\n번역 완료!")
        print(f"  방향: {result['source_lang']} → {result['target_lang']}")
        print(f"  글자 수: {result['total_chars']:,}자")
        print(f"  토큰: {result['input_tokens']:,} + {result['output_tokens']:,}")
        print(f"  비용: ${result['cost_usd']:.4f}")
        print(f"  결과: {result['output_file']}")
        print(f"\n--- 번역 결과 ---")
        print(result["translated_text"])
        return

    # 파일/폴더 번역
    target = Path(args.path)
    if not target.exists():
        print(f"오류: 경로를 찾을 수 없습니다: {target}")
        sys.exit(1)

    # 번역할 파일 목록 수집
    if target.is_file():
        files = [target]
    else:
        files = sorted(
            f for f in target.iterdir()
            if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
        )

    if not files:
        print(f"오류: 지원하는 파일이 없습니다. ({', '.join(SUPPORTED_EXTENSIONS)})")
        sys.exit(1)

    print(f"번역 대상: {len(files)}개 파일")
    print(f"출력 디렉토리: {output_dir}/")
    print()

    total_cost = 0
    success_count = 0

    for i, filepath in enumerate(files, 1):
        print(f"[{i}/{len(files)}] {filepath.name}...", end=" ", flush=True)
        try:
            result = translate_file(str(filepath), output_dir)
            total_cost += result["cost_usd"]
            success_count += 1
            print(
                f"완료 ({result['source_lang']}→{result['target_lang']}, "
                f"{result['total_chars']:,}자, ${result['cost_usd']:.4f})"
            )
        except Exception as e:
            print(f"실패: {e}")
            logger.error(f"번역 실패 ({filepath.name}): {e}", exc_info=True)

    print(f"\n결과: {success_count}/{len(files)}개 완료, 총 비용: ${total_cost:.4f}")


# ============================================================
# CLI: status 명령
# ============================================================
def cmd_status(args):
    """번역 통계를 출력합니다."""
    database.init_db()

    stats = database.get_all_stats()
    cache = database.get_cache_stats()

    print("=== AutoTranslater 현황 ===")
    print(f"총 번역 건수: {stats['total_count']}건")
    print(f"총 번역 글자: {stats['total_chars']:,}자")
    print(f"총 사용 토큰: {stats['total_tokens']:,}개")
    print(f"총 API 비용:  ${stats['total_cost']:.4f}")
    print(f"캐시 항목:    {cache['entries']}개")
    print(f"캐시 절약:    {cache['saved_tokens']:,}토큰")


# ============================================================
# CLI: history 명령
# ============================================================
def cmd_history(args):
    """최근 번역 기록을 출력합니다."""
    database.init_db()

    limit = args.limit if hasattr(args, "limit") else 10
    logs = database.get_recent_logs(limit)

    if not logs:
        print("번역 기록이 없습니다.")
        return

    print(f"최근 번역 기록 ({len(logs)}건):")
    for entry in logs:
        print(
            f"  [{entry['timestamp'][:16]}] {entry.get('subject', '')} / "
            f"{entry.get('plan', '')} / "
            f"{entry.get('source_lang', '?')}→{entry.get('target_lang', '?')} / "
            f"{entry.get('tokens_used', 0):,}토큰 / "
            f"${entry.get('estimated_cost_usd', 0):.4f}"
        )


# ============================================================
# CLI 진입점
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description="AutoTranslater - AI 기반 자동 번역 도구",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "사용 예시:\n"
            "  python main.py translate document.docx     # 단일 파일 번역\n"
            "  python main.py translate ./docs/            # 폴더 내 파일 일괄 번역\n"
            '  python main.py translate --text "Hello"     # 텍스트 직접 번역\n'
            "  python main.py status                      # 번역 통계\n"
            "  python main.py history                     # 최근 번역 기록"
        ),
    )
    subparsers = parser.add_subparsers(dest="command", help="사용 가능한 명령어")

    # translate
    p_translate = subparsers.add_parser("translate", help="파일/폴더/텍스트 번역")
    p_translate.add_argument("path", nargs="?", help="번역할 파일 또는 폴더 경로")
    p_translate.add_argument("--text", "-t", help="직접 번역할 텍스트")
    p_translate.set_defaults(func=cmd_translate)

    # status
    p_status = subparsers.add_parser("status", help="번역 통계 확인")
    p_status.set_defaults(func=cmd_status)

    # history
    p_history = subparsers.add_parser("history", help="최근 번역 기록")
    p_history.add_argument("-n", "--limit", type=int, default=10, help="표시할 기록 수")
    p_history.set_defaults(func=cmd_history)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command == "translate" and not args.path and not args.text:
        print("오류: 번역할 파일 경로 또는 --text 옵션을 지정해주세요.")
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
