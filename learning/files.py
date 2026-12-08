"""Разбор вложений: какие файлы принимаем и как достаём из них текст для модели."""
import io
import re
from pathlib import Path

MAX_UPLOAD = 4 * 1024 * 1024        # Vercel принимает тело запроса до ~4,5 МБ
MAX_IMAGE = 2 * 1024 * 1024         # фото сжимаются на устройстве, обычно 200–600 КБ
MAX_TEXT = 20000                    # сколько символов файла сохраняем для модели

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
TEXT_EXT = {
    ".txt", ".md", ".csv", ".tsv", ".json", ".xml", ".yaml", ".yml", ".ini", ".log",
    ".py", ".sql", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".java", ".kt", ".c", ".h",
    ".cpp", ".hpp", ".cs", ".go", ".rs", ".php", ".rb", ".swift", ".dart", ".sh", ".r", ".m", ".ipynb",
}
DOC_EXT = {".pdf", ".docx"}
AUDIO_TYPES = ("audio/",)


class Rejected(Exception):
    """Файл не подходит: сообщение показываем ученику как есть."""


def kind_of(name, mime):
    ext = Path(name).suffix.lower()
    if mime in IMAGE_TYPES or ext in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        return "image"
    if mime.startswith(AUDIO_TYPES) or ext in {".webm", ".ogg", ".mp3", ".m4a", ".wav", ".oga", ".opus"}:
        return "audio"
    if ext in TEXT_EXT or ext in DOC_EXT or mime.startswith("text/"):
        return "file"
    raise Rejected("Такой тип файла пока не поддерживается. Подойдут фото, PDF, Word (.docx), текст, таблицы CSV и код.")


def _clean(text):
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text(name, raw):
    """Текст из файла. Для PDF без текстового слоя (скан) вернёт пустую строку."""
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        try:
            reader = PdfReader(io.BytesIO(raw))
            parts = []
            for page in reader.pages[:60]:
                parts.append(page.extract_text() or "")
                if sum(map(len, parts)) > MAX_TEXT:
                    break
            return _clean("\n\n".join(parts))[:MAX_TEXT]
        except Exception as e:  # повреждённый или зашифрованный PDF
            raise Rejected("Не получилось прочитать PDF. Возможно, он защищён паролем или повреждён.") from e
    if ext == ".docx":
        import docx
        try:
            d = docx.Document(io.BytesIO(raw))
        except Exception as e:
            raise Rejected("Не получилось прочитать файл Word. Сохрани его как .docx и попробуй снова.") from e
        lines = [p.text for p in d.paragraphs]
        for table in d.tables:
            for row in table.rows:
                lines.append(" | ".join(c.text.strip() for c in row.cells))
        return _clean("\n".join(lines))[:MAX_TEXT]
    if ext == ".ipynb":
        import json
        try:
            nb = json.loads(raw.decode("utf-8", "replace"))
            cells = ["".join(c.get("source", [])) for c in nb.get("cells", [])]
            return _clean("\n\n".join(cells))[:MAX_TEXT]
        except ValueError:
            pass
    for enc in ("utf-8", "cp1251"):
        try:
            return _clean(raw.decode(enc))[:MAX_TEXT]
        except UnicodeDecodeError:
            continue
    return _clean(raw.decode("utf-8", "replace"))[:MAX_TEXT]


def safe_name(name):
    name = Path(str(name or "file")).name
    name = re.sub(r"[\x00-\x1f<>:\"/\\|?*]", "_", name).strip(" .") or "file"
    return name[:160]
