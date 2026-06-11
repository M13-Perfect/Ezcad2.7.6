from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class FileType(Enum):
    BITMAP = "bitmap"
    VECTOR = "vector"
    UNSUPPORTED = "unsupported"


BITMAP_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff"}
VECTOR_EXTENSIONS = {".dxf", ".plt", ".ai", ".svg"}
SUPPORTED_EXTENSIONS = BITMAP_EXTENSIONS | VECTOR_EXTENSIONS


def normalize_extension(extension: str) -> str:
    normalized = extension.strip().lower()
    if normalized and not normalized.startswith("."):
        normalized = f".{normalized}"
    return normalized


def classify_extension(extension: str) -> FileType:
    normalized = normalize_extension(extension)
    if normalized in BITMAP_EXTENSIONS:
        return FileType.BITMAP
    if normalized in VECTOR_EXTENSIONS:
        return FileType.VECTOR
    return FileType.UNSUPPORTED


@dataclass(frozen=True)
class LayoutRule:
    keyword: str
    x: float
    y: float
    width: float
    height: float
    rotation: float = 0
    note: str = ""

    @property
    def normalized_keyword(self) -> str:
        return self.keyword.strip().lower()


@dataclass(frozen=True)
class MaterialFile:
    path: str
    file_type: FileType

    @property
    def name(self) -> str:
        return Path(self.path).name


@dataclass(frozen=True)
class LayoutMatch:
    material_file: MaterialFile
    rule: LayoutRule | None = None

    @property
    def is_blocked(self) -> bool:
        return self.rule is None or self.material_file.file_type is FileType.UNSUPPORTED

    @property
    def status(self) -> str:
        if self.material_file.file_type is FileType.UNSUPPORTED:
            return "unsupported"
        if self.rule is None:
            return "missing rule"
        return "ready"
