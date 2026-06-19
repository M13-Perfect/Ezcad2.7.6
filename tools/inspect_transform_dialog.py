r"""一次性探测脚本:导出 EZCAD「变换」对话框的控件结构。

用途
----
给 EZCAD「导入后自动居中」功能做准备。运行后会把 EZCAD 主窗口、以及
「变换(Ctrl+T)」对话框里每一个子控件的【类名 / 控件ID / 文字 / 屏幕坐标】
全部 dump 到控制台,并写入脚本同目录的 transform_dialog_dump.txt。

把那个 txt 的内容发回给我,我就能写出"精确定位 X/Y 输入框 → 填 0 → 点应用"
的可靠自动化(不用盲发键盘)。

怎么跑
------
1) 打开 EZCAD,导入一个矢量文件并**选中**它;
2) 按 **Ctrl+T** 打开「变换」对话框,确保它显示着;
3) 命令行运行(任意已装 Python 3 的环境都行,无需第三方库):
       py -3.12  路径\inspect_transform_dialog.py
   或：python  路径\inspect_transform_dialog.py
4) 把生成的 transform_dialog_dump.txt 发我。

只读取窗口信息,不会改动 EZCAD 里的任何东西。
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

# Make handle-returning calls 64-bit safe.
user32.GetParent.restype = wintypes.HWND
user32.GetParent.argtypes = [wintypes.HWND]
kernel32.OpenProcess.restype = wintypes.HANDLE


def get_text(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 2)
    user32.GetWindowTextW(hwnd, buf, length + 2)
    return buf.value


def get_class(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def get_rect(hwnd: int) -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return (rect.left, rect.top, rect.right, rect.bottom)


def process_exe(hwnd: int) -> str:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
        return ""
    finally:
        kernel32.CloseHandle(handle)


def top_level_windows() -> list[int]:
    found: list[int] = []

    def callback(hwnd: int, _lparam: int) -> bool:
        if user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    user32.EnumWindows(_WNDENUMPROC(callback), 0)
    return found


def descendants(hwnd: int) -> list[int]:
    found: list[int] = []

    def callback(child: int, _lparam: int) -> bool:
        found.append(child)
        return True

    user32.EnumChildWindows(hwnd, _WNDENUMPROC(callback), 0)
    return found


def dump_window(hwnd: int, lines: list[str]) -> None:
    lines.append("=" * 78)
    lines.append(f"WINDOW  hwnd={hwnd}  class={get_class(hwnd)!r}  title={get_text(hwnd)!r}")
    lines.append(f"        rect={get_rect(hwnd)}")
    lines.append(f"        exe ={process_exe(hwnd)}")
    children = descendants(hwnd)
    lines.append(f"        {len(children)} descendant control(s):")
    for child in children:
        ctrl_id = user32.GetDlgCtrlID(child)
        parent = user32.GetParent(child) or 0
        visible = "vis" if user32.IsWindowVisible(child) else "hid"
        text = get_text(child)
        if len(text) > 50:
            text = text[:50] + "…"
        lines.append(
            f"   - hwnd={child} id={ctrl_id} parent={parent} [{visible}] "
            f"class={get_class(child)!r} text={text!r} rect={get_rect(child)}"
        )


def main() -> None:
    lines: list[str] = []
    tops = top_level_windows()

    ezcad_windows = [h for h in tops if "ezcad" in process_exe(h).lower()]
    transform_windows = [h for h in tops if "变换" in get_text(h) or "变換" in get_text(h)]

    lines.append("# 所有可见顶层窗口(标题 / 类名 / 进程):")
    for hwnd in tops:
        title = get_text(hwnd)
        if not title:
            continue
        lines.append(f"  hwnd={hwnd} title={title!r} class={get_class(hwnd)!r} exe={Path(process_exe(hwnd)).name}")
    lines.append("")

    targets = list(dict.fromkeys(transform_windows + ezcad_windows))
    if not targets:
        lines.append("!! 没找到 EZCAD 或「变换」窗口。请确认 EZCAD 开着、变换框已打开(Ctrl+T),再重跑。")
    else:
        lines.append("# 目标窗口的控件树(优先「变换」窗口,其次 EZCAD 主窗口):")
        for hwnd in targets:
            dump_window(hwnd, lines)

    report = "\n".join(lines)
    print(report)
    out_path = Path(__file__).resolve().parent / "transform_dialog_dump.txt"
    out_path.write_text(report, encoding="utf-8")
    print("\n" + "=" * 78)
    print(f"已写入: {out_path}")
    print("把这个文件的内容发回即可。")


if __name__ == "__main__":
    main()
