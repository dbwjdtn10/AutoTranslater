"""파일 파싱 및 생성 모듈 - txt, docx, pdf, xlsx, pptx, html 지원"""

import os
from pathlib import Path
from typing import Optional

from logger_setup import logger

SUPPORTED_EXTENSIONS = {".txt", ".docx", ".pdf", ".xlsx", ".pptx", ".html", ".htm"}


def extract_text(filename: str, data: bytes) -> str:
    """파일에서 텍스트를 추출합니다."""
    ext = Path(filename).suffix.lower()

    if ext == ".txt":
        for encoding in ["utf-8", "cp949", "euc-kr", "latin-1"]:
            try:
                return data.decode(encoding)
            except (UnicodeDecodeError, LookupError):
                continue
        logger.warning(f"인코딩 감지 실패, UTF-8 대체 문자로 처리: {filename}")
        return data.decode("utf-8", errors="replace")

    elif ext == ".docx":
        from docx import Document
        import io

        doc = Document(io.BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs)

    elif ext == ".pdf":
        from PyPDF2 import PdfReader
        import io

        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    elif ext == ".xlsx":
        return _extract_xlsx(data, filename)

    elif ext == ".pptx":
        return _extract_pptx(data, filename)

    elif ext in (".html", ".htm"):
        return _extract_html(data, filename)

    else:
        logger.warning(f"지원하지 않는 파일 형식: {ext}")
        return ""


def _extract_xlsx(data: bytes, filename: str) -> str:
    """Excel 파일에서 텍스트를 추출합니다."""
    try:
        from openpyxl import load_workbook
        import io

        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        texts = []
        for sheet in wb:
            sheet_texts = []
            for row in sheet.iter_rows():
                row_values = [str(cell.value) for cell in row if cell.value is not None]
                if row_values:
                    sheet_texts.append("\t".join(row_values))
            if sheet_texts:
                texts.append(f"[{sheet.title}]\n" + "\n".join(sheet_texts))
        wb.close()
        return "\n\n".join(texts)
    except ImportError:
        logger.warning(f"openpyxl 미설치, xlsx 파싱 불가: {filename}")
        return ""
    except Exception as e:
        logger.warning(f"xlsx 파싱 실패 ({filename}): {e}")
        return ""


def _extract_pptx(data: bytes, filename: str) -> str:
    """PowerPoint 파일에서 텍스트를 추출합니다."""
    try:
        from pptx import Presentation
        import io

        prs = Presentation(io.BytesIO(data))
        texts = []
        for i, slide in enumerate(prs.slides, 1):
            slide_texts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        if para.text.strip():
                            slide_texts.append(para.text)
            if slide_texts:
                texts.append(f"[슬라이드 {i}]\n" + "\n".join(slide_texts))
        return "\n\n".join(texts)
    except ImportError:
        logger.warning(f"python-pptx 미설치, pptx 파싱 불가: {filename}")
        return ""
    except Exception as e:
        logger.warning(f"pptx 파싱 실패 ({filename}): {e}")
        return ""


def _extract_html(data: bytes, filename: str) -> str:
    """HTML 파일에서 텍스트를 추출합니다."""
    try:
        from bs4 import BeautifulSoup

        # 인코딩 시도
        for enc in ["utf-8", "cp949", "euc-kr", "latin-1"]:
            try:
                html_str = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            html_str = data.decode("utf-8", errors="replace")

        soup = BeautifulSoup(html_str, "html.parser")

        # script, style 태그 제거
        for tag in soup(["script", "style"]):
            tag.decompose()

        return soup.get_text(separator="\n", strip=True)
    except ImportError:
        logger.warning(f"beautifulsoup4 미설치, html 파싱 불가: {filename}")
        return ""
    except Exception as e:
        logger.warning(f"html 파싱 실패 ({filename}): {e}")
        return ""


def _create_pdf(output_path: str, text: str) -> Optional[str]:
    """PDF 파일 생성을 시도합니다. 한글 폰트 자동 탐색."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        font_name = "Helvetica"
        font_candidates = [
            "C:/Windows/Fonts/malgun.ttf",
            "C:/Windows/Fonts/gulim.ttc",
            "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
            "/System/Library/Fonts/AppleSDGothicNeo.ttc",
        ]
        for fp in font_candidates:
            if os.path.exists(fp):
                try:
                    pdfmetrics.registerFont(TTFont("KoreanFont", fp))
                    font_name = "KoreanFont"
                    break
                except Exception:
                    continue

        style = ParagraphStyle(
            "TranslatedText",
            fontName=font_name,
            fontSize=10,
            leading=14,
            wordWrap="CJK",
        )

        doc = SimpleDocTemplate(output_path, pagesize=A4)
        story = []
        for para in text.split("\n"):
            if para.strip():
                safe = para.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                story.append(Paragraph(safe, style))
            else:
                story.append(Spacer(1, 12))

        if not story:
            story.append(Spacer(1, 12))

        doc.build(story)
        return output_path

    except ImportError:
        logger.info("reportlab 미설치 → PDF 출력 불가, TXT로 대체")
        return None
    except Exception as e:
        logger.warning(f"PDF 생성 실패: {e}")
        return None


def create_translated_file(filename: str, translated_text: str, output_dir: str) -> str:
    """번역된 텍스트를 파일로 저장합니다."""
    ext = Path(filename).suffix.lower()
    stem = Path(filename).stem
    output_name = f"{stem}_translated{ext}"
    output_path = os.path.join(output_dir, output_name)

    if ext == ".txt":
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(translated_text)

    elif ext == ".docx":
        from docx import Document

        doc = Document()
        for para in translated_text.split("\n"):
            if para.strip():
                doc.add_paragraph(para)
        doc.save(output_path)

    elif ext == ".pdf":
        pdf_path = os.path.join(output_dir, f"{stem}_translated.pdf")
        result = _create_pdf(pdf_path, translated_text)
        if result:
            output_path = result
        else:
            txt_path = os.path.join(output_dir, f"{stem}_translated.txt")
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(translated_text)
            output_path = txt_path

    elif ext in (".xlsx", ".pptx", ".html", ".htm"):
        # 복합 포맷은 TXT로 출력
        txt_path = os.path.join(output_dir, f"{stem}_translated.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(translated_text)
        output_path = txt_path
        logger.info(f"{ext} → TXT로 변환하여 출력")

    return output_path
