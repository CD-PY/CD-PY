"""Deterministic G1 proposal file parsers, security validation, and template builders.

Supports ONLY: .docx, .xlsx, .md, and text-based .pdf (<= 5MB).
Rejects legacy .doc/.xls, executables, macros, ZIP bombs, and empty/scanned PDFs.
"""

from datetime import datetime, timedelta
import io
import json
import os
import re
import unicodedata
from xml.sax.saxutils import escape as xml_escape
import xml.etree.ElementTree as ET
import zipfile

try:
    import openpyxl
except ImportError:  # pragma: no cover
    openpyxl = None

try:
    import docx as python_docx
except ImportError:  # pragma: no cover
    python_docx = None

try:
    import pypdf as pdf_lib
except ImportError:  # pragma: no cover
    try:
        import PyPDF2 as pdf_lib
    except ImportError:  # pragma: no cover
        pdf_lib = None

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas as rl_canvas
except ImportError:  # pragma: no cover
    A4 = None
    rl_canvas = None


MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_ZIP_ENTRIES = 200
MAX_ZIP_UNCOMPRESSED_BYTES = 20 * 1024 * 1024  # 20 MB
MAX_ZIP_COMPRESSION_RATIO = 100.0
MAX_PDF_PAGES = 50
MAX_AI_TEXT_CHARS = 12000

ALLOWED_EXTENSIONS = frozenset({".docx", ".xlsx", ".md", ".pdf"})
LEGACY_OFFICE_EXTENSIONS = frozenset({".doc", ".xls", ".ppt"})
MACRO_OFFICE_EXTENSIONS = frozenset({".docm", ".xlsm", ".xlsb", ".pptm", ".dotm", ".xltm"})

ALLOWED_MIMETYPES = {
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
        "application/zip",
    },
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
        "application/zip",
    },
    ".md": {
        "text/markdown",
        "text/x-markdown",
        "text/plain",
        "application/octet-stream",
    },
    ".pdf": {
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    },
}

TEMPLATE_SPECS = {
    "docx": {
        "filename": "CDPY_BieuMau_DeXuat_G1.docx",
        "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    },
    "xlsx": {
        "filename": "CDPY_BieuMau_DeXuat_G1.xlsx",
        "mimetype": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    },
    "md": {
        "filename": "CDPY_BieuMau_DeXuat_G1.md",
        "mimetype": "text/markdown; charset=utf-8",
    },
    "pdf": {
        "filename": "CDPY_BieuMau_DeXuat_G1.pdf",
        "mimetype": "application/pdf",
    },
}

SAMPLE_G1_DATA = {
    "event_name": "Hội thảo Chuyển đổi số & AI 2027",
    "date_begin": "20/11/2027 08:30",
    "date_end": "20/11/2027 17:00",
    "venue_name": "Hội trường A - 123 Nguyễn Huệ, Quận 1, TP.HCM",
    "seats_max": 200,
    "description": "Hội thảo chia sẻ ứng dụng AI và quản lý sự kiện dành cho doanh nghiệp.",
    "tickets": [
        {"name": "Vé VIP", "price": 500000, "seats_max": 50},
        {"name": "Vé Tiêu chuẩn", "price": 200000, "seats_max": 150},
    ],
}

SAMPLE_G1_DATA_ASCII = {
    "event_name": "Hoi thao Chuyen doi so va AI 2027",
    "date_begin": "20/11/2027 08:30",
    "date_end": "20/11/2027 17:00",
    "venue_name": "Hoi truong A - 123 Nguyen Hue, Quan 1, TP.HCM",
    "seats_max": 200,
    "description": "Hoi thao chia se ung dung AI va quan ly su kien danh cho doanh nghiep.",
    "tickets": [
        {"name": "Ve VIP", "price": 500000, "seats_max": 50},
        {"name": "Ve Tieu chuan", "price": 200000, "seats_max": 150},
    ],
}

_FIELD_KEY_ALIASES = {
    "ten su kien": "event_name",
    "event name": "event_name",
    "ten du an": "event_name",
    "tieu de su kien": "event_name",
    "ngay bat dau": "date_begin",
    "thoi gian bat dau": "date_begin",
    "start date": "date_begin",
    "date begin": "date_begin",
    "ngay ket thuc": "date_end",
    "thoi gian ket thuc": "date_end",
    "end date": "date_end",
    "date end": "date_end",
    "dia diem": "venue_name",
    "dia diem / online": "venue_name",
    "dia diem to chuc": "venue_name",
    "venue": "venue_name",
    "location": "venue_name",
    "suc chua": "seats_max",
    "suc chua toi da": "seats_max",
    "suc chua du kien": "seats_max",
    "quy mo": "seats_max",
    "quy mo / suc chua": "seats_max",
    "capacity": "seats_max",
    "seats max": "seats_max",
    "muc tieu": "description",
    "mo ta": "description",
    "mo ta ngan": "description",
    "muc tieu / mo ta": "description",
    "muc tieu / mo ta ngan": "description",
    "muc tieu / ghi chu g1": "description",
    "ghi chu g1": "description",
    "description": "description",
    "goal": "description",
}

_WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


class G1FileValidationError(ValueError):
    """Raised when an uploaded file violates format, size, or security constraints."""


def _strip_accents(text):
    if not text:
        return ""
    text = text.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _normalize_label(text):
    cleaned = _strip_accents(str(text or "")).lower()
    cleaned = re.sub(r"[*_`#>\-\[\]]+", " ", cleaned)
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    cleaned = cleaned.split(":", 1)[0]
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,:;-/")
    return cleaned


def _match_field_key(label):
    norm = _normalize_label(label)
    if not norm:
        return None
    if norm in _FIELD_KEY_ALIASES:
        return _FIELD_KEY_ALIASES[norm]
    for alias, field_key in _FIELD_KEY_ALIASES.items():
        if norm.startswith(alias):
            return field_key
    return None


def _parse_dt_value(val):
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val.replace(tzinfo=None)
    text = str(val).strip()
    if not text:
        return None
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"(\d{1,2})[hH](\d{2})", r"\1:\2", text)
    text = re.sub(r"(\d{1,2})[hH]\b", r"\1:00", text)

    fmts = (
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%Y-%m-%d",
    )
    for fmt in fmts:
        try:
            dt = datetime.strptime(text, fmt)
            if fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
                dt = dt.replace(hour=9, minute=0)
            return dt
        except ValueError:
            continue
    return None


def _parse_int_value(val):
    if val is None or isinstance(val, bool):
        return 0
    if isinstance(val, (int, float)):
        return max(0, int(val))
    text = str(val).strip()
    m = re.search(r"(\d{1,6})", text.replace(".", "").replace(",", ""))
    return int(m.group(1)) if m else 0


def _parse_price_value(val):
    if val is None or isinstance(val, bool):
        return 0.0
    if isinstance(val, (int, float)):
        return max(0.0, float(val))
    text = str(val).strip()
    if not text:
        return 0.0
    norm = _strip_accents(text).lower()
    if "mien phi" in norm or "free" in norm:
        return 0.0
    m_unit = re.search(r"(\d+(?:[.,]\d+)?)\s*(tr|trieu|k|nghin|ngan)\b", norm)
    if m_unit:
        num = float(m_unit.group(1).replace(",", "."))
        unit = m_unit.group(2)
        if unit in ("tr", "trieu"):
            return max(0.0, num * 1_000_000.0)
        return max(0.0, num * 1_000.0)
    digits = re.sub(r"[^\d]", "", text)
    return float(digits) if digits else 0.0


def _clean_ticket_row(name_val, price_val, qty_val):
    name = " ".join(str(name_val or "").split()).strip(" .,:;-|")
    if not name:
        return None
    norm_name = _strip_accents(name).lower()
    if norm_name in ("ten hang ve", "hang ve", "loai ve", "ticket name", "ticket", "---"):
        return None
    if set(name) <= {"-", "=", "_", "|", " "}:
        return None
    price = _parse_price_value(price_val)
    seats_max = _parse_int_value(qty_val)
    if seats_max <= 0:
        return None
    return {
        "name": name[:120],
        "price": price,
        "seats_max": min(seats_max, 100000),
    }


def _validate_ooxml_zip(raw_bytes, ext):
    if not raw_bytes.startswith(b"PK\x03\x04"):
        raise G1FileValidationError(
            f"File {ext} không đúng cấu trúc OOXML hợp lệ (sai chữ ký ZIP)."
        )
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes), "r")
    except zipfile.BadZipFile as exc:
        raise G1FileValidationError(f"File {ext} bị hỏng hoặc không thể giải nén.") from exc

    with zf:
        infos = zf.infolist()
        if not infos:
            raise G1FileValidationError(f"File {ext} rỗng.")
        if len(infos) > MAX_ZIP_ENTRIES:
            raise G1FileValidationError(
                f"Từ chối file {ext}: số lượng thành phần nén ({len(infos)}) vượt giới hạn an toàn (nghi ngờ ZIP bomb)."
            )

        total_uncompressed = 0
        names = set()
        for info in infos:
            fname = info.filename
            lower_name = fname.lower()
            names.add(lower_name)

            if fname.startswith("/") or ".." in fname.replace("\\", "/").split("/"):
                raise G1FileValidationError(
                    f"Từ chối file {ext}: phát hiện đường dẫn không an toàn trong gói nén."
                )

            # Reject embedded VBA macros
            if (
                "vbaproject" in lower_name
                or "vbadata" in lower_name
                or "macrosheets/" in lower_name
                or (lower_name.endswith(".bin") and (lower_name.startswith("word/") or lower_name.startswith("xl/")))
            ):
                raise G1FileValidationError(
                    f"Từ chối file {ext}: phát hiện thành phần macro nhúng (không được phép vì lý do bảo mật)."
                )

            total_uncompressed += info.file_size
            if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise G1FileValidationError(
                    f"Từ chối file {ext}: dung lượng sau giải nén vượt 20MB (nghi ngờ ZIP bomb)."
                )
            if info.compress_size > 0:
                ratio = info.file_size / float(info.compress_size)
                if ratio > MAX_ZIP_COMPRESSION_RATIO:
                    raise G1FileValidationError(
                        f"Từ chối file {ext}: tỉ lệ nén bất thường ({ratio:.0f}x — nghi ngờ ZIP bomb)."
                    )
            elif info.file_size > 1024 * 1024:
                raise G1FileValidationError(
                    f"Từ chối file {ext}: phát hiện cấu trúc nén bất thường (nghi ngờ ZIP bomb)."
                )

        required_entry = "word/document.xml" if ext == ".docx" else "xl/workbook.xml"
        if required_entry not in names:
            raise G1FileValidationError(
                f"File {ext} thiếu cấu trúc chuẩn ({required_entry})."
            )


def validate_g1_upload(raw_bytes, filename, mimetype=None):
    """Validate uploaded G1 proposal file against format, size, and security rules."""
    if not filename or not str(filename).strip():
        raise G1FileValidationError("Thiếu tên file tải lên.")
    if not raw_bytes or not isinstance(raw_bytes, (bytes, bytearray)):
        raise G1FileValidationError("Nội dung file rỗng.")
    raw_bytes = bytes(raw_bytes)

    if len(raw_bytes) > MAX_FILE_SIZE_BYTES:
        mb = len(raw_bytes) / (1024.0 * 1024.0)
        raise G1FileValidationError(
            f"File vượt quá dung lượng tối đa 5MB (hiện tại: {mb:.2f}MB)."
        )

    ext = os.path.splitext(str(filename).strip())[1].lower()
    if ext in LEGACY_OFFICE_EXTENSIONS:
        raise G1FileValidationError(
            f"Không hỗ trợ định dạng cũ '{ext}' (Word/Excel 97–2003). Vui lòng dùng .docx, .xlsx, .md hoặc .pdf có text."
        )
    if ext in MACRO_OFFICE_EXTENSIONS:
        raise G1FileValidationError(
            f"Từ chối định dạng có macro '{ext}' vì lý do bảo mật."
        )
    if ext not in ALLOWED_EXTENSIONS:
        raise G1FileValidationError(
            f"Định dạng '{ext or 'không rõ'}' không được hỗ trợ. Chỉ chấp nhận: .docx, .xlsx, .md, .pdf."
        )

    if mimetype:
        clean_mime = str(mimetype).split(";", 1)[0].strip().lower()
        if clean_mime and clean_mime not in ALLOWED_MIMETYPES[ext]:
            raise G1FileValidationError(
                f"MIME type '{clean_mime}' không khớp với định dạng {ext}."
            )

    if ext in (".docx", ".xlsx"):
        _validate_ooxml_zip(raw_bytes, ext)
    elif ext == ".pdf":
        head = raw_bytes[:32].lstrip()
        if not head.startswith(b"%PDF-"):
            raise G1FileValidationError("File .pdf không đúng định dạng PDF hợp lệ (sai header %PDF-).")
    elif ext == ".md":
        if b"\x00" in raw_bytes:
            raise G1FileValidationError("File .md chứa dữ liệu nhị phân không hợp lệ.")
        try:
            decoded = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise G1FileValidationError("File .md phải được mã hóa UTF-8 hợp lệ.") from exc
        if not decoded.strip():
            raise G1FileValidationError("File .md rỗng.")

    return ext


# ----------------------------------------------------------------------
# Deterministic Parsers (4 Formats)
# ----------------------------------------------------------------------
def _empty_fields():
    return {
        "event_name": None,
        "date_begin": None,
        "date_end": None,
        "venue_name": None,
        "seats_max": 0,
        "description": None,
        "tickets": [],
    }


def _assign_field(fields_dict, key, value):
    if value is None:
        return
    if key == "event_name":
        text = " ".join(str(value).split()).strip()
        if text and not fields_dict["event_name"]:
            fields_dict["event_name"] = text[:200]
    elif key == "date_begin":
        dt = _parse_dt_value(value)
        if dt and not fields_dict["date_begin"]:
            fields_dict["date_begin"] = dt
    elif key == "date_end":
        dt = _parse_dt_value(value)
        if dt and not fields_dict["date_end"]:
            fields_dict["date_end"] = dt
    elif key == "venue_name":
        text = " ".join(str(value).split()).strip()
        if text and not fields_dict["venue_name"]:
            fields_dict["venue_name"] = text[:200]
    elif key == "seats_max":
        seats = _parse_int_value(value)
        if seats > 0 and not fields_dict["seats_max"]:
            fields_dict["seats_max"] = min(seats, 100000)
    elif key == "description":
        text = " ".join(str(value).split()).strip()
        if text and not fields_dict["description"]:
            fields_dict["description"] = text[:2000]


def _parse_lines_deterministic(lines, fields_dict):
    """Parse key:value lines and pipe-delimited ticket rows from plain text/Markdown/PDF."""
    in_ticket_section = False
    for raw_line in lines:
        line = str(raw_line or "").strip()
        if not line:
            continue
        norm_line = _strip_accents(line).lower()
        if "hang ve" in norm_line and ("gia ve" in norm_line or "so luong" in norm_line):
            in_ticket_section = True
            continue

        # Pipe-delimited table row: | Vé VIP | 500000 | 50 |
        if "|" in line:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 3:
                ticket = _clean_ticket_row(cells[0], cells[1], cells[2])
                if ticket:
                    fields_dict["tickets"].append(ticket)
                    continue
            elif len(cells) == 2 and not in_ticket_section:
                fkey = _match_field_key(cells[0])
                if fkey:
                    _assign_field(fields_dict, fkey, cells[1])
                    continue

        # Key: Value line — handle Markdown bold "**Label:** Value" first (even if label contains ':')
        m_md_bold = re.match(r"^[\-\*\•\s]*\*\*(.+?)\*\*\s*[:：]?\s*(.+)$", line)
        if m_md_bold:
            label_part = m_md_bold.group(1).rstrip(":： ")
            val_part = m_md_bold.group(2).strip().strip("*`")
            fkey = _match_field_key(label_part)
            if fkey and val_part:
                _assign_field(fields_dict, fkey, val_part)
                continue

        # Plain Key: Value line (supports "Tên sự kiện: ...")
        m_kv = re.match(r"^[\-\*\•\s]*\*?\*?([^:\n]{2,60}?)\*?\*?\s*[:：]\s*(.+)$", line)
        if m_kv:
            fkey = _match_field_key(m_kv.group(1))
            if fkey:
                _assign_field(fields_dict, fkey, m_kv.group(2).strip().strip("*`"))
                continue

        # Bullet ticket line: "- Vé VIP - 500000 - 50 vé"
        if in_ticket_section:
            parts = [p.strip() for p in re.split(r"\s*[|;]\s*|\s+-\s+", line.lstrip("-*• "))]
            if len(parts) >= 3:
                ticket = _clean_ticket_row(parts[0], parts[1], parts[2])
                if ticket:
                    fields_dict["tickets"].append(ticket)


def _parse_xlsx(raw_bytes):
    if openpyxl is None:  # pragma: no cover
        raise G1FileValidationError("Thiếu thư viện openpyxl để đọc file .xlsx.")
    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    fields_dict = _empty_fields()
    text_lines = []
    try:
        for ws in wb.worksheets:
            in_ticket_table = False
            for row in ws.iter_rows(values_only=True):
                cells = [c for c in row if c is not None and str(c).strip() != ""]
                if not cells:
                    continue
                row_vals = [row[i] if i < len(row) else None for i in range(max(3, len(row)))]
                c0 = str(row_vals[0] or "").strip()
                c1 = row_vals[1]
                c2 = row_vals[2]
                text_lines.append(" | ".join(str(c).strip() for c in cells))

                norm0 = _strip_accents(c0).lower()
                if "ten hang ve" in norm0 or ("hang ve" in norm0 and len(cells) >= 3):
                    in_ticket_table = True
                    continue

                if in_ticket_table:
                    ticket = _clean_ticket_row(c0, c1, c2)
                    if ticket:
                        fields_dict["tickets"].append(ticket)
                        continue
                    # If row is actually another key-value pair, exit ticket table
                    if _match_field_key(c0):
                        in_ticket_table = False

                fkey = _match_field_key(c0)
                if fkey and c1 is not None and str(c1).strip() != "":
                    _assign_field(fields_dict, fkey, c1)
                elif len(cells) == 1:
                    _parse_lines_deterministic([c0], fields_dict)
    finally:
        wb.close()
    return fields_dict, "\n".join(text_lines)


def _extract_docx_tables_and_paragraphs(raw_bytes):
    if python_docx is not None:
        doc = python_docx.Document(io.BytesIO(raw_bytes))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        tables = []
        for tbl in doc.tables:
            rows = []
            for row in tbl.rows:
                rows.append([cell.text.strip() for cell in row.cells])
            tables.append(rows)
        return paragraphs, tables

    # Fallback pure-stdlib XML reader when python-docx is not installed in base odoo:19.0 image
    with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    body = root.find("w:body", _WORD_NS)
    if body is None:
        return [], []

    paragraphs = []
    tables = []
    for child in body:
        tag = child.tag.split("}")[-1]
        if tag == "p":
            txt = "".join(t.text or "" for t in child.findall(".//w:t", _WORD_NS)).strip()
            if txt:
                paragraphs.append(txt)
        elif tag == "tbl":
            rows = []
            for tr in child.findall("w:tr", _WORD_NS):
                cells = []
                for tc in tr.findall("w:tc", _WORD_NS):
                    cell_txt = " ".join(
                        "".join(t.text or "" for t in p.findall(".//w:t", _WORD_NS)).strip()
                        for p in tc.findall(".//w:p", _WORD_NS)
                    ).strip()
                    cells.append(cell_txt)
                if cells:
                    rows.append(cells)
            if rows:
                tables.append(rows)
    return paragraphs, tables


def _parse_docx(raw_bytes):
    paragraphs, tables = _extract_docx_tables_and_paragraphs(raw_bytes)
    fields_dict = _empty_fields()
    text_lines = list(paragraphs)

    for rows in tables:
        is_ticket_tbl = False
        for row in rows:
            if not any(cell.strip() for cell in row):
                continue
            text_lines.append(" | ".join(cell.strip() for cell in row if cell.strip()))
            norm0 = _strip_accents(row[0]).lower()
            if len(row) >= 3 and ("hang ve" in norm0 or "ticket" in norm0):
                is_ticket_tbl = True
                continue
            if is_ticket_tbl and len(row) >= 3:
                ticket = _clean_ticket_row(row[0], row[1], row[2])
                if ticket:
                    fields_dict["tickets"].append(ticket)
                continue
            if len(row) >= 2:
                fkey = _match_field_key(row[0])
                if fkey and row[1].strip():
                    _assign_field(fields_dict, fkey, row[1])

    _parse_lines_deterministic(paragraphs, fields_dict)
    return fields_dict, "\n".join(text_lines)


def _parse_md(raw_bytes):
    text = raw_bytes.decode("utf-8")
    fields_dict = _empty_fields()
    _parse_lines_deterministic(text.splitlines(), fields_dict)
    return fields_dict, text


def _parse_pdf(raw_bytes):
    if pdf_lib is None:  # pragma: no cover
        raise G1FileValidationError("Thiếu thư viện pypdf/PyPDF2 để đọc file .pdf.")
    try:
        reader = pdf_lib.PdfReader(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise G1FileValidationError("File .pdf bị hỏng hoặc không thể đọc.") from exc

    if getattr(reader, "is_encrypted", False):
        raise G1FileValidationError("Không hỗ trợ file .pdf có mật khẩu bảo vệ.")

    pages = list(reader.pages)[:MAX_PDF_PAGES]
    extracted_parts = []
    for page in pages:
        try:
            txt = page.extract_text() or ""
        except Exception:
            txt = ""
        if txt.strip():
            extracted_parts.append(txt.strip())

    full_text = "\n".join(extracted_parts).strip()
    if not full_text:
        raise G1FileValidationError(
            "File .pdf không có lớp văn bản (PDF rỗng hoặc PDF ảnh scan/OCR). "
            "Vui lòng dùng PDF có text hoặc tải biểu mẫu chuẩn."
        )

    fields_dict = _empty_fields()
    _parse_lines_deterministic(full_text.splitlines(), fields_dict)
    return fields_dict, full_text


def _compute_missing_g1(fields_dict):
    missing = []
    if not (fields_dict.get("event_name") or "").strip():
        missing.append("Tên sự kiện")
    if not fields_dict.get("date_begin") or not fields_dict.get("date_end"):
        missing.append("Ngày bắt đầu / kết thúc")
    if not (fields_dict.get("venue_name") or "").strip():
        missing.append("Địa điểm / Online")
    if not fields_dict.get("seats_max") or fields_dict["seats_max"] <= 0:
        missing.append("Sức chứa tối đa")
    if not (fields_dict.get("description") or "").strip():
        missing.append("Mục tiêu / Mô tả ngắn")
    return missing


def parse_g1_file(raw_bytes, filename, mimetype=None):
    """Validate and deterministically parse a G1 proposal file (.docx, .xlsx, .md, .pdf)."""
    ext = validate_g1_upload(raw_bytes, filename, mimetype=mimetype)
    if ext == ".xlsx":
        fields_dict, raw_text = _parse_xlsx(raw_bytes)
    elif ext == ".docx":
        fields_dict, raw_text = _parse_docx(raw_bytes)
    elif ext == ".md":
        fields_dict, raw_text = _parse_md(raw_bytes)
    elif ext == ".pdf":
        fields_dict, raw_text = _parse_pdf(raw_bytes)
    else:  # pragma: no cover
        raise G1FileValidationError(f"Định dạng không hỗ trợ: {ext}")

    # Default date_end to +3h if date_begin exists and date_end is missing or invalid
    if fields_dict["date_begin"] and (
        not fields_dict["date_end"] or fields_dict["date_end"] <= fields_dict["date_begin"]
    ):
        fields_dict["date_end"] = fields_dict["date_begin"] + timedelta(hours=3)

    missing = _compute_missing_g1(fields_dict)
    bounded_text = (raw_text or "").strip()[:MAX_AI_TEXT_CHARS]
    return {
        "format": ext.lstrip("."),
        "parser_mode": "deterministic",
        "fields": fields_dict,
        "raw_text": bounded_text,
        "is_complete_g1": len(missing) == 0,
        "missing_g1_fields": missing,
    }


# ----------------------------------------------------------------------
# Prompt Injection Defense & AI Proposal Sanitization
# ----------------------------------------------------------------------
def wrap_untrusted_file_content(text):
    """Wrap extracted free-text inside delimiter tags and neutralize closing tag spoofing."""
    cleaned = (text or "").strip()[:MAX_AI_TEXT_CHARS]
    cleaned = re.sub(r"</?\s*untrusted_file_content\s*>", "[TAG_STRIPPED]", cleaned, flags=re.IGNORECASE)
    return f"<untrusted_file_content>\n{cleaned}\n</untrusted_file_content>"


def parse_ai_g1_json_proposal(raw_output):
    """Strictly parse and whitelist G1 fields from AI JSON output (never allows actions/RBAC bypass)."""
    if not raw_output:
        return {}
    if isinstance(raw_output, dict):
        data = raw_output
    else:
        text = str(raw_output).strip()
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return {}
        try:
            data = json.loads(text[start : end + 1])
        except (TypeError, ValueError):
            return {}
    if not isinstance(data, dict):
        return {}

    result = _empty_fields()
    _assign_field(result, "event_name", data.get("event_name"))
    _assign_field(result, "date_begin", data.get("date_begin"))
    _assign_field(result, "date_end", data.get("date_end"))
    _assign_field(result, "venue_name", data.get("venue_name"))
    _assign_field(result, "seats_max", data.get("seats_max"))
    _assign_field(result, "description", data.get("description"))

    raw_tickets = data.get("tickets")
    if isinstance(raw_tickets, list):
        for item in raw_tickets[:20]:
            if isinstance(item, dict):
                t = _clean_ticket_row(item.get("name"), item.get("price"), item.get("seats_max"))
                if t:
                    result["tickets"].append(t)

    if result["date_begin"] and (not result["date_end"] or result["date_end"] <= result["date_begin"]):
        result["date_end"] = result["date_begin"] + timedelta(hours=3)
    return result


# ----------------------------------------------------------------------
# Standard Template Builders (.docx, .xlsx, .md, .pdf)
# ----------------------------------------------------------------------
def _build_md_template():
    d = SAMPLE_G1_DATA
    lines = [
        "# BIỂU MẪU ĐỀ XUẤT SỰ KIỆN — CỔNG G1 (CD-PY)",
        "",
        "## 1. Thông tin sự kiện (Bắt buộc 5/5 mục cho Cổng G1 — giữ nguyên tên trường trước dấu ':')",
        f"- **Tên sự kiện:** {d['event_name']}",
        f"- **Ngày bắt đầu (giờ VN):** {d['date_begin']}",
        f"- **Ngày kết thúc (giờ VN):** {d['date_end']}",
        f"- **Địa điểm / Online (Ghi rõ địa chỉ hoặc 'Online'):** {d['venue_name']}",
        f"- **Sức chứa tối đa (số nguyên > 0):** {d['seats_max']}",
        f"- **Mục tiêu / Mô tả ngắn:** {d['description']}",
        "",
        "## 2. Hạng vé & Giá vé dự kiến (Chuẩn bị cho Cổng G2 — Tổng số lượng vé = Sức chứa)",
        "| Tên hạng vé | Giá vé (VNĐ) | Số lượng vé |",
        "| --- | ---: | ---: |",
    ]
    for t in d["tickets"]:
        lines.append(f"| {t['name']} | {t['price']} | {t['seats_max']} |")
    lines.append("")
    return "\n".join(lines).encode("utf-8")


def _build_xlsx_template():
    if openpyxl is None:  # pragma: no cover
        raise G1FileValidationError("Thiếu thư viện openpyxl để tạo biểu mẫu .xlsx.")
    d = SAMPLE_G1_DATA
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DeXuat_G1"
    ws.append(["BIỂU MẪU ĐỀ XUẤT SỰ KIỆN — CỔNG G1 (CD-PY)"])
    ws.append(["Trường thông tin (không sửa cột này)", "Giá trị đề xuất (chỉnh sửa cột này)"])
    ws.append(["Tên sự kiện", d["event_name"]])
    ws.append(["Ngày bắt đầu (DD/MM/YYYY HH:MM — giờ VN)", d["date_begin"]])
    ws.append(["Ngày kết thúc (DD/MM/YYYY HH:MM — giờ VN)", d["date_end"]])
    ws.append(["Địa điểm / Online (Ghi rõ địa chỉ hoặc 'Online')", d["venue_name"]])
    ws.append(["Sức chứa tối đa (số nguyên > 0)", d["seats_max"]])
    ws.append(["Mục tiêu / Mô tả ngắn", d["description"]])
    ws.append([])
    ws.append(["Tên hạng vé", "Giá vé (VNĐ)", "Số lượng vé"])
    for t in d["tickets"]:
        ws.append([t["name"], t["price"], t["seats_max"]])
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def _build_docx_template():
    d = SAMPLE_G1_DATA
    if python_docx is not None:
        doc = python_docx.Document()
        doc.add_heading("BIỂU MẪU ĐỀ XUẤT SỰ KIỆN — CỔNG G1 (CD-PY)", level=1)
        tbl1 = doc.add_table(rows=1, cols=2)
        tbl1.rows[0].cells[0].text = "Trường thông tin"
        tbl1.rows[0].cells[1].text = "Giá trị đề xuất"
        for k, v in (
            ("Tên sự kiện", d["event_name"]),
            ("Ngày bắt đầu (DD/MM/YYYY HH:MM — giờ VN)", d["date_begin"]),
            ("Ngày kết thúc (DD/MM/YYYY HH:MM — giờ VN)", d["date_end"]),
            ("Địa điểm / Online (Ghi rõ địa chỉ hoặc 'Online')", d["venue_name"]),
            ("Sức chứa tối đa (số nguyên > 0)", str(d["seats_max"])),
            ("Mục tiêu / Mô tả ngắn", d["description"]),
        ):
            r = tbl1.add_row().cells
            r[0].text = k
            r[1].text = v

        doc.add_heading("Hạng vé & Giá vé dự kiến (G2)", level=2)
        tbl2 = doc.add_table(rows=1, cols=3)
        tbl2.rows[0].cells[0].text = "Tên hạng vé"
        tbl2.rows[0].cells[1].text = "Giá vé (VNĐ)"
        tbl2.rows[0].cells[2].text = "Số lượng vé"
        for t in d["tickets"]:
            r = tbl2.add_row().cells
            r[0].text = t["name"]
            r[1].text = str(t["price"])
            r[2].text = str(t["seats_max"])
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()

    # Pure-stdlib minimal valid OOXML .docx builder (works in base odoo:19.0 without python-docx)
    def _row_xml(cells):
        tcs = "".join(
            f"<w:tc><w:p><w:r><w:t xml:space=\"preserve\">{xml_escape(str(c))}</w:t></w:r></w:p></w:tc>"
            for c in cells
        )
        return f"<w:tr>{tcs}</w:tr>"

    info_rows = [
        ("Trường thông tin (không sửa cột này)", "Giá trị đề xuất (chỉnh sửa cột này)"),
        ("Tên sự kiện", d["event_name"]),
        ("Ngày bắt đầu (DD/MM/YYYY HH:MM — giờ VN)", d["date_begin"]),
        ("Ngày kết thúc (DD/MM/YYYY HH:MM — giờ VN)", d["date_end"]),
        ("Địa điểm / Online (Ghi rõ địa chỉ hoặc 'Online')", d["venue_name"]),
        ("Sức chứa tối đa (số nguyên > 0)", str(d["seats_max"])),
        ("Mục tiêu / Mô tả ngắn", d["description"]),
    ]
    ticket_rows = [("Tên hạng vé", "Giá vé (VNĐ)", "Số lượng vé")] + [
        (t["name"], str(t["price"]), str(t["seats_max"])) for t in d["tickets"]
    ]
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        "<w:p><w:r><w:t>BIỂU MẪU ĐỀ XUẤT SỰ KIỆN — CỔNG G1 (CD-PY)</w:t></w:r></w:p>"
        f"<w:tbl>{''.join(_row_xml(r) for r in info_rows)}</w:tbl>"
        "<w:p><w:r><w:t>Hạng vé &amp; Giá vé dự kiến (G2)</w:t></w:r></w:p>"
        f"<w:tbl>{''.join(_row_xml(r) for r in ticket_rows)}</w:tbl>"
        "</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zf.writestr("_rels/.rels", rels_xml.encode("utf-8"))
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))
    return buf.getvalue()


def _build_pdf_template():
    d = SAMPLE_G1_DATA_ASCII
    lines = [
        "BIEU MAU DE XUAT SU KIEN - CONG G1 (CD-PY)",
        "",
        f"Ten su kien: {d['event_name']}",
        f"Ngay bat dau: {d['date_begin']}",
        f"Ngay ket thuc: {d['date_end']}",
        f"Dia diem / Online: {d['venue_name']}",
        f"Suc chua toi da: {d['seats_max']}",
        f"Muc tieu / Mo ta ngan: {d['description']}",
        "",
        "Ten hang ve | Gia ve (VND) | So luong ve",
    ]
    for t in d["tickets"]:
        lines.append(f"{t['name']} | {t['price']} | {t['seats_max']}")

    if rl_canvas is not None and A4 is not None:
        buf = io.BytesIO()
        c = rl_canvas.Canvas(buf, pagesize=A4)
        c.setFont("Helvetica", 11)
        y = 800
        for line in lines:
            c.drawString(48, y, line)
            y -= 20
        c.showPage()
        c.save()
        return buf.getvalue()

    # Minimal valid PDF 1.4 fallback when reportlab is unavailable
    def _pdf_escape(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    stream_lines = ["BT", "/F1 11 Tf", "48 780 Td", "18 TL"]
    for idx, line in enumerate(lines):
        if idx == 0:
            stream_lines.append(f"({_pdf_escape(line)}) Tj")
        else:
            stream_lines.append(f"T* ({_pdf_escape(line)}) Tj")
    stream_lines.append("ET")
    stream_bytes = "\n".join(stream_lines).encode("latin-1")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        (
            f"5 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream endobj\n"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def build_g1_template(fmt):
    """Build and return (bytes, filename, mimetype) for one of: docx, xlsx, md, pdf."""
    fmt_clean = str(fmt or "").strip().lower().lstrip(".")
    if fmt_clean not in TEMPLATE_SPECS:
        raise G1FileValidationError(f"Định dạng biểu mẫu không hợp lệ: {fmt_clean}")
    spec = TEMPLATE_SPECS[fmt_clean]
    if fmt_clean == "docx":
        data = _build_docx_template()
    elif fmt_clean == "xlsx":
        data = _build_xlsx_template()
    elif fmt_clean == "md":
        data = _build_md_template()
    else:
        data = _build_pdf_template()
    return data, spec["filename"], spec["mimetype"]

