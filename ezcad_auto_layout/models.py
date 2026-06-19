from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class FileType(str, Enum):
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
    material: MaterialFile
    rule: LayoutRule | None = None

    @property
    def is_importable(self) -> bool:
        """Whether this file can be sent to the engraving software at all.

        Only the file *type* matters. A supported vector/bitmap is importable
        even when no layout rule matched it — the rule is optional metadata that
        does not position anything, so a missing rule must NOT block import.
        Only unsupported types (e.g. .txt) genuinely cannot be imported.
        """
        return self.material.file_type is not FileType.UNSUPPORTED

    @property
    def is_blocked(self) -> bool:
        # "Blocked" == cannot be imported. A missing rule no longer blocks it;
        # only an unsupported file type does.
        return not self.is_importable

    @property
    def status(self) -> str:
        if self.material.file_type is FileType.UNSUPPORTED:
            return "unsupported"
        if self.rule is None:
            return "missing rule"
        return "ready"
