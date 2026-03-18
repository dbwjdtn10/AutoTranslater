<div align="center">

# AutoTranslater

**Claude API 기반 자동 문서 번역 도구**

한국어 ↔ 영어를 자동 감지하여 번역하며, 다양한 문서 형식을 지원합니다.

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://python.org)
[![Claude API](https://img.shields.io/badge/Claude_API-Anthropic-6B4FBB)](https://anthropic.com)
[![Tests](https://img.shields.io/badge/Tests-51_passed-brightgreen)](tests/)
[![License](https://img.shields.io/badge/License-MIT-blue)](#)

</div>

---

## 주요 기능

| 기능 | 설명 |
|:-----|:-----|
| **다중 파일 형식** | `.txt` `.docx` `.pdf` `.xlsx` `.pptx` `.html` 지원 |
| **자동 언어 감지** | 한국어/영어 자동 판별 후 반대 언어로 번역 |
| **대용량 문서 처리** | 문장 경계 기반 청크 분할로 긴 문서도 안정적 번역 |
| **번역 캐시** | SHA256 해시 기반 중복 번역 방지, API 비용 절감 |
| **사용량 관리** | 일일/월간 쿼타 및 비용 자동 추적 |
| **웹 데모** | Streamlit 기반 브라우저 UI |
| **CLI** | 단일 파일, 폴더 일괄, 텍스트 직접 입력 |

---

## 아키텍처

```
┌─────────────────┐     ┌────────────────────┐     ┌─────────────┐
│  CLI (main.py)  │────▶│  translator_engine  │────▶│  Claude API │
│  Web (web_app)  │     │  · 언어 감지         │     └─────────────┘
└────────┬────────┘     │  · 청크 분할         │
         │              │  · 재시도/백오프       │
         ▼              └──────────┬───────────┘
┌─────────────────┐                │
│  file_handler   │     ┌──────────▼───────────┐
│  · 텍스트 추출   │     │  database (SQLite)   │
│  · 결과 파일 생성 │     │  · 번역 캐시          │
│  · 인코딩 감지   │     │  · 사용량 통계        │
└─────────────────┘     └──────────────────────┘
```

---

## 기술 스택

| 분류 | 기술 |
|:-----|:-----|
| **언어** | Python 3.10+ |
| **AI / 번역** | Anthropic Claude API, langdetect |
| **문서 처리** | python-docx, PyPDF2, openpyxl, python-pptx, BeautifulSoup4, ReportLab |
| **데이터베이스** | SQLite (WAL 모드, 컨텍스트 매니저) |
| **웹 UI** | Streamlit |
| **테스트** | pytest (51개 테스트 케이스) |

---

## 빠른 시작

### 1. 설치

```bash
git clone https://github.com/dbwjdtn10/AutoTranslater.git
cd AutoTranslater
pip install -r requirements.txt
```

### 2. API 키 설정

```bash
cp .env.example .env
```

`.env` 파일을 열어 `ANTHROPIC_API_KEY`를 설정합니다.

### 3. 실행

```bash
# 샘플 파일 번역
python main.py translate samples/sample_ko.txt

# 폴더 일괄 번역
python main.py translate samples/

# 텍스트 직접 번역
python main.py translate --text "안녕하세요, 반갑습니다."

# 웹 데모
streamlit run web_app.py
```

---

## 사용 예시

### CLI 번역

```
$ python main.py translate samples/sample_ko.txt

번역 대상: 1개 파일
출력 디렉토리: output/

[1/1] sample_ko.txt... 완료 (ko→en, 312자, $0.0045)

결과: 1/1개 완료, 총 비용: $0.0045
```

### 통계 확인

```
$ python main.py status

=== AutoTranslater 현황 ===
총 번역 건수: 15건
총 번역 글자: 24,350자
총 사용 토큰: 31,200개
총 API 비용:  $0.1872
캐시 항목:    8개
캐시 절약:    12,400토큰
```

---

## 기술적 의사결정

<details>
<summary><b>문장 경계 기반 청크 분할</b></summary>

긴 문서를 번역할 때 단순히 글자 수로 자르면 문맥이 끊깁니다.
정규식(`(?<=[.!?。\n])\s+`)으로 문장 경계를 감지하여 자연스러운 단위로 분할합니다.

```python
# translator_engine.py
sentence_end = re.compile(r"(?<=[.!?。\n])\s+")
sentences = sentence_end.split(text)
```

</details>

<details>
<summary><b>SHA256 해시 기반 번역 캐시</b></summary>

동일한 텍스트 + 소스언어 조합을 해시하여 캐시합니다.
반복 번역 시 API 호출 없이 캐시에서 즉시 반환하여 비용을 절감합니다.

```python
# database.py
def _hash_text(text: str, source_lang: str) -> str:
    return hashlib.sha256(f"{source_lang}:{text}".encode()).hexdigest()
```

</details>

<details>
<summary><b>Exponential Backoff 재시도</b></summary>

API Rate Limit, 연결 오류, 서버 오류에 대해 지수적으로 증가하는 대기 시간(30s, 60s, 90s)으로 재시도합니다.
복구 불가능한 클라이언트 오류(4xx)는 즉시 실패 처리합니다.

</details>

<details>
<summary><b>한국어 인코딩 자동 감지</b></summary>

한국어 텍스트 파일은 UTF-8, CP949, EUC-KR 등 다양한 인코딩이 사용됩니다.
순차적으로 디코딩을 시도하여 인코딩을 자동 감지합니다.

```python
# file_handler.py
encodings = ["utf-8", "cp949", "euc-kr", "latin-1"]
for enc in encodings:
    try:
        return data.decode(enc)
    except (UnicodeDecodeError, LookupError):
        continue
```

</details>

---

## 테스트

```bash
pytest -v
```

51개 테스트가 다음 영역을 커버합니다:

| 테스트 파일 | 영역 | 케이스 |
|:-----------|:-----|:------:|
| `test_chunking.py` | 텍스트 청크 분할 | 8 |
| `test_cost.py` | 비용 계산 (input/output 분리) | 5 |
| `test_database.py` | DB CRUD, 캐시, 블랙리스트 | 13 |
| `test_file_parsing.py` | 파일 파싱, 인코딩 감지 | 8 |
| `test_language.py` | 언어 감지 (한/영) | 8 |
| `test_plan.py` | 플랜 판별 | 6 |
| `test_quota.py` | 사용자 쿼타 관리 | 5 |

---

## 프로젝트 구조

```
AutoTranslater/
├── main.py                 # CLI 진입점 (번역, 통계, 이력)
├── web_app.py              # Streamlit 웹 데모
├── translator_engine.py    # 번역 엔진 (Claude API, 청크 분할, 캐시, 재시도)
├── file_handler.py         # 파일 처리 (텍스트 추출, 결과 파일 생성)
├── database.py             # SQLite DB (번역 기록, 캐시, 쿼타, 통계)
├── config.py               # 환경변수 기반 설정 관리
├── logger_setup.py         # 로깅 설정 (로테이팅 파일 핸들러)
├── samples/                # 데모용 샘플 파일
│   ├── sample_ko.txt
│   └── sample_en.txt
├── tests/                  # 테스트 (pytest, 51개 케이스)
│   ├── test_chunking.py
│   ├── test_cost.py
│   ├── test_database.py
│   ├── test_file_parsing.py
│   ├── test_language.py
│   ├── test_plan.py
│   └── test_quota.py
├── .env.example            # 환경변수 템플릿
├── requirements.txt        # 의존성 목록
└── README.md
```

---

<div align="center">

**Built with [Claude API](https://anthropic.com) by Anthropic**

</div>
