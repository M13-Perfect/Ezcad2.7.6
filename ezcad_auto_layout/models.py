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
    def is_blocked(self) -> bool:
        return self.rule is None or self.material.file_type is FileType.UNSUPPORTED

    @property
    def status(self) -> str:
        if self.material.file_type is FileType.UNSUPPORTED:
            return "unsupported"
        if self.rule is None:
            return "missing rule"
        return "ready"


@dataclass
class MaterialGroup:
    """One design (e.g. ``1~4042176032-1``) with its interchangeable format variants.

    The dxf/png/svg files of a single design are alternate formats of the same
    artwork, not separate pieces, so they are folded into one selectable row.
    ``selected_index`` is the variant that will actually be imported.
    """

    key: str
    name: str
    variants: list[LayoutMatch]
    selected_index: int = 0

    @property
    def selected(self) -> LayoutMatch:
        return self.variants[self.selected_index]
