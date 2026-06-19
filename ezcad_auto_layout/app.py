from __future__ import annotations

import datetime
from collections import Counter
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

try:
    from PIL import Image
except ImportError:  # Preview degrades to text-only when Pillow is missing.
    Image = None

from .config import DEFAULT_CONFIG_PATH, EngravingProfile, Settings, load_settings, save_settings
from .ezcad_automation import (
    EngravingWindowNotFound,
    EzcadAutomation,
    build_import_actions,
    parse_hotkey,
)
from .models import FileType, LayoutMatch, LayoutRule, MaterialFile
from .rules import apply_layout_rules, has_blocked_matches
from .search import find_materials


_STALE_RESULTS_TITLE = "搜索结果已过期"
_STALE_RESULTS_MESSAGE = "请重新搜索素材"
_PREVIEW_MAX_SIZE = (200, 200)
_PREVIEW_SIBLING_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp")
RuleSignature = tuple[tuple[str, float, float, float, float, float, str], ...]

# Palette — a dark, rounded look matching the approved mockup.
_BLUE = "#2563eb"
_BLUE_HOVER = "#1d4ed8"
_GREEN = "#22c55e"
_RED = "#ef4444"
_GHOST_TEXT = ("gray10", "gray90")
_PILL_FG = ("#dcdcdc", "#3a3a3a")
_PILL_TEXT = ("#444444", "#bbbbbb")
_BAD_FG = ("#f3c6c6", "#5a2a2a")
_BAD_TEXT = ("#7a1f1f", "#f0bcbc")
_DUP_FG = ("#fbeec2", "#4a4322")
_SELECTED_FG = ("#d6e4ff", "#23344d")
_ROW_FG = "transparent"


class AutoLayoutApp:
    def __init__(self, root: ctk.CTk):
        self.root = root
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.root.title("EZCAD 自动导入")
        try:
            self.root.minsize(360, 320)
        except tk.TclError:
            pass

        self.settings = load_settings(DEFAULT_CONFIG_PATH)
        self.matches: list[LayoutMatch] = []
        self.materials: list[MaterialFile] = []
        self.checked: set[int] = set()
        self.selected_index: int | None = None
        self.rows: list[dict] = []
        self.last_search_order = ""
        self.last_material_root = ""
        self.last_rule_signature: RuleSignature = ()
        self._preview_photo = None

        self.profiles: list[EngravingProfile] = list(self.settings.profiles)
        self.rules: list[LayoutRule] = list(self.settings.rules)
        active = self.settings.active
        self.order_var = tk.StringVar(master=root)
        self.material_root_var = tk.StringVar(master=root, value=self.settings.material_root)
        self.active_profile_var = tk.StringVar(master=root, value=active.name if active else "")
        self.profile_path_var = tk.StringVar(master=root, value=active.exe_path if active else "")
        self.always_on_top_var = tk.BooleanVar(master=root, value=self.settings.always_on_top)
        self.auto_center_var = tk.BooleanVar(master=root, value=self.settings.auto_center)
        self.profile_combo: ctk.CTkOptionMenu | None = None

        self._build_ui()
        # Pin above the engraving software; re-arm the scan box on activation.
        self.root.wm_attributes("-topmost", self.settings.always_on_top)
        self.root.bind("<Activate>", self._on_window_activated)

    # ----- layout -------------------------------------------------------
    def _build_ui(self) -> None:
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        card = ctk.CTkFrame(self.root, corner_radius=12)
        card.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(3, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        top.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(top, text="EZCAD 自动导入", font=ctk.CTkFont(size=15, weight="bold")).grid(
            row=0, column=0, sticky="w"
        )
        self.pin_button = ctk.CTkButton(top, text="📌", width=32, command=self.toggle_always_on_top)
        self.pin_button.grid(row=0, column=1, padx=(0, 6))
        ctk.CTkButton(
            top, text="⚙", width=32, fg_color="transparent", border_width=1, text_color=_GHOST_TEXT,
            command=self.open_settings,
        ).grid(row=0, column=2)

        order = ctk.CTkFrame(card, fg_color="transparent")
        order.grid(row=1, column=0, sticky="ew", padx=12, pady=6)
        order.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(order, text="订单号").grid(row=0, column=0, padx=(0, 8))
        self.order_entry = ctk.CTkEntry(order, height=34, textvariable=self.order_var)
        self.order_entry.grid(row=0, column=1, sticky="ew")
        self.order_entry.bind("<Return>", self._search_from_order_entry)
        self.order_entry.bind("<KP_Enter>", self._search_from_order_entry)
        self.order_entry.focus_set()
        self.search_button = ctk.CTkButton(
            order, text="🔍 搜索", width=78, fg_color="transparent", border_width=1,
            text_color=_GHOST_TEXT, command=self.search_materials,
        )
        self.search_button.grid(row=0, column=2, padx=(8, 0))

        self.status_label = ctk.CTkLabel(card, text="", anchor="w")
        self.status_label.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 2))

        self.results_list = ctk.CTkScrollableFrame(card, fg_color=("#f2f2f2", "#2b2b2b"))
        self.results_list.grid(row=3, column=0, sticky="nsew", padx=12)
        self.results_list.grid_columnconfigure(0, weight=1)

        self.preview_visible = False
        self.preview_toggle = ctk.CTkButton(
            card, text="▸ 预览", width=70, height=24, fg_color="transparent",
            text_color=_GHOST_TEXT, anchor="w", command=self.toggle_preview,
        )
        self.preview_toggle.grid(row=4, column=0, sticky="w", padx=12, pady=(6, 0))
        self.preview_container = ctk.CTkFrame(card, fg_color="transparent")
        self.preview_container.grid_columnconfigure(0, weight=1)
        self.preview_image_label = ctk.CTkLabel(self.preview_container, text="点击文件查看预览")
        self.preview_image_label.grid(row=0, column=0, sticky="ew", pady=(4, 2))
        self.preview_info_label = ctk.CTkLabel(
            self.preview_container, text="", justify="left", anchor="w", text_color=("gray35", "gray65")
        )
        self.preview_info_label.grid(row=1, column=0, sticky="ew")

        bottom = ctk.CTkFrame(card, fg_color="transparent")
        bottom.grid(row=6, column=0, sticky="ew", padx=12, pady=10)
        bottom.grid_columnconfigure(1, weight=1)
        ctk.CTkButton(
            bottom, text="全选", width=64, fg_color="transparent", border_width=1,
            text_color=_GHOST_TEXT, command=self.select_all_results,
        ).grid(row=0, column=0)
        ctk.CTkButton(
            bottom, text="⬆  导入", fg_color=_BLUE, hover_color=_BLUE_HOVER, command=self.confirm_and_import
        ).grid(row=0, column=1, sticky="ew", padx=8)

        self._refresh_pin_button()

    def _refresh_pin_button(self) -> None:
        pinned = self.always_on_top_var.get()
        self.pin_button.configure(
            fg_color=_BLUE if pinned else "transparent",
            border_width=0 if pinned else 1,
            text_color=("white", "white") if pinned else _GHOST_TEXT,
        )

    # ----- window behaviour --------------------------------------------
    def toggle_always_on_top(self) -> None:
        self.always_on_top_var.set(not self.always_on_top_var.get())
        self._apply_always_on_top()
        self._refresh_pin_button()

    def _apply_always_on_top(self) -> None:
        self.root.wm_attributes("-topmost", self.always_on_top_var.get())
        self._persist_software_settings()

    def _on_window_activated(self, _event: tk.Event | None = None) -> None:
        # Re-arm the scan box when the window is brought to the front (e.g. the
        # operator clicks it after working in EZCAD), so the scanner lands here.
        self._arm_order_entry()

    def _arm_order_entry(self) -> None:
        try:
            self.order_entry.focus_set()
            inner = getattr(self.order_entry, "_entry", None)
            if inner is not None:
                inner.select_range(0, tk.END)
                inner.icursor(tk.END)
        except tk.TclError:
            pass

    def toggle_preview(self) -> None:
        self.preview_visible = not self.preview_visible
        if self.preview_visible:
            self.preview_container.grid(row=5, column=0, sticky="ew", padx=12)
            self.preview_toggle.configure(text="▾ 预览")
            self._update_preview()
        else:
            self.preview_container.grid_remove()
            self.preview_toggle.configure(text="▸ 预览")

    # ----- search + results --------------------------------------------
    def _search_from_order_entry(self, _event: tk.Event | None) -> str:
        self.search_materials()
        return "break"

    def search_materials(self) -> None:
        order_number = self.order_var.get().strip()
        if not order_number:
            messagebox.showwarning("缺少订单号", "请输入订单号")
            return

        material_root = self.material_root_var.get().strip()
        materials = find_materials(material_root, order_number)
        self.materials = materials
        self.matches = apply_layout_rules(materials, self.rules)
        self.last_search_order = order_number
        self.last_material_root = material_root
        self.last_rule_signature = self._rule_signature(self.rules)
        self._refresh_results()
        self._update_search_status()
        if not self.matches:
            messagebox.showinfo("未找到素材", "没有找到匹配素材")
        self._arm_order_entry()

    def _update_search_status(self) -> None:
        if not self.matches:
            self.status_label.configure(text="")
            return
        matched = {match.rule.keyword for match in self.matches if match.rule is not None}
        missing: list[str] = []
        seen: set[str] = set()
        for rule in self.rules:
            if rule.keyword not in matched and rule.keyword not in seen:
                missing.append(rule.keyword)
                seen.add(rule.keyword)
        count = len(self.matches)
        if missing:
            self.status_label.configure(
                text=f"⚠ 找到 {count} 个素材，但规则【{'、'.join(missing)}】未匹配到素材，请确认是否漏件",
                text_color=_RED,
            )
        else:
            self.status_label.configure(text=f"✓ 已找到 {count} 个素材", text_color=_GREEN)

    def _refresh_results(self) -> None:
        for child in self.results_list.winfo_children():
            child.destroy()
        self.rows = []
        self.checked = set()
        self.selected_index = None
        name_counts = Counter(Path(m.material.path).name.lower() for m in self.matches)
        first_checked = False
        for index, match in enumerate(self.matches):
            duplicate = name_counts[Path(match.material.path).name.lower()] > 1
            # Default to importing only the first importable file; the operator
            # ticks any extra files (or hits 全选).
            checked = (not first_checked) and match.is_importable
            if checked:
                first_checked = True
            self._add_result_row(index, match, duplicate, checked)
        if self.preview_visible:
            self._update_preview()

    def _add_result_row(self, index: int, match: LayoutMatch, duplicate: bool, checked: bool) -> None:
        row = ctk.CTkFrame(
            self.results_list, corner_radius=6, fg_color=_DUP_FG if duplicate else _ROW_FG
        )
        row.grid(sticky="ew", padx=2, pady=2)
        row.grid_columnconfigure(1, weight=1)

        var = tk.BooleanVar(master=self.root, value=checked and match.is_importable)
        if var.get():
            self.checked.add(index)
        check = ctk.CTkCheckBox(
            row, text="", width=24, checkbox_width=20, checkbox_height=20,
            variable=var, command=lambda i=index, v=var: self._on_toggle(i, v),
        )
        if not match.is_importable:
            check.configure(state="disabled")
        check.grid(row=0, column=0, padx=(6, 8), pady=4)

        name = Path(match.material.path).name
        label = ctk.CTkLabel(row, text=name, anchor="w")
        label.grid(row=0, column=1, sticky="w")

        extension = Path(match.material.path).suffix.lower().lstrip(".") or match.material.file_type.value
        if match.is_importable:
            pill = ctk.CTkLabel(row, text=extension, fg_color=_PILL_FG, text_color=_PILL_TEXT, corner_radius=6, width=46)
        else:
            pill = ctk.CTkLabel(row, text="不支持", fg_color=_BAD_FG, text_color=_BAD_TEXT, corner_radius=6, width=52)
        pill.grid(row=0, column=2, padx=(4, 6))

        for widget in (row, label):
            widget.bind("<Button-1>", lambda _e, i=index: self._select_row(i))
        self.rows.append(
            {"index": index, "var": var, "frame": row, "importable": match.is_importable, "duplicate": duplicate}
        )

    def _on_toggle(self, index: int, var: tk.BooleanVar) -> None:
        if var.get():
            self.checked.add(index)
        else:
            self.checked.discard(index)

    def _select_row(self, index: int) -> None:
        self.selected_index = index
        for entry in self.rows:
            base = _DUP_FG if entry["duplicate"] else _ROW_FG
            entry["frame"].configure(fg_color=_SELECTED_FG if entry["index"] == index else base)
        if not self.preview_visible:
            self.toggle_preview()
        else:
            self._update_preview()

    def select_all_results(self) -> None:
        for entry in self.rows:
            if not entry["importable"]:
                continue
            entry["var"].set(True)
            self.checked.add(entry["index"])

    def _checked_result_matches(self) -> list[LayoutMatch]:
        return [self.matches[i] for i in range(len(self.matches)) if i in self.checked]

    # ----- preview ------------------------------------------------------
    def _update_preview(self, _event: tk.Event | None = None) -> None:
        match = self._selected_preview_match()
        if match is None:
            self._preview_photo = None
            self.preview_image_label.configure(image=None, text="点击文件查看预览")
            self.preview_info_label.configure(text="")
            return
        path = Path(match.material.path)
        self.preview_info_label.configure(text=self._preview_info_text(path))
        source = self._resolve_preview_source(path, match.material.file_type)
        if source is None:
            self._set_preview_image(None, "无预览")
            return
        if Image is None:
            self._set_preview_image(None, "未安装 Pillow，无法显示图片")
            return
        try:
            with Image.open(source) as image:
                image = image.copy()
            image.thumbnail(_PREVIEW_MAX_SIZE)
            photo = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
        except Exception as exc:  # noqa: BLE001 - surface any decode failure inline
            self._set_preview_image(None, f"预览失败: {exc}")
            return
        self._set_preview_image(photo, "" if source == path else f"预览来源: {source.name}")

    def _selected_preview_match(self) -> LayoutMatch | None:
        if self.selected_index is None:
            return None
        if 0 <= self.selected_index < len(self.matches):
            return self.matches[self.selected_index]
        return None

    def _set_preview_image(self, photo: object, caption: str) -> None:
        self._preview_photo = photo
        if photo is None:
            self.preview_image_label.configure(image=None, text=caption)
        else:
            self.preview_image_label.configure(image=photo, text=caption, compound="top")

    @staticmethod
    def _resolve_preview_source(path: Path, file_type: FileType) -> Path | None:
        if file_type is FileType.BITMAP:
            return path if path.exists() else None
        if file_type is FileType.VECTOR:
            for extension in _PREVIEW_SIBLING_EXTENSIONS:
                candidate = path.with_suffix(extension)
                if candidate.exists():
                    return candidate
        return None

    @staticmethod
    def _preview_info_text(path: Path) -> str:
        lines = [f"文件: {path.name}", f"目录: {path.parent}"]
        try:
            stat = path.stat()
        except OSError:
            lines.append("文件不存在")
            return "\n".join(lines)
        if stat.st_size < 1024:
            size_text = f"{stat.st_size} B"
        else:
            size_text = f"{stat.st_size / 1024:.1f} KB"
        modified = datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        lines.append(f"大小: {size_text}")
        lines.append(f"修改: {modified}")
        return "\n".join(lines)

    # ----- import -------------------------------------------------------
    def confirm_and_import(self) -> None:
        if not self.matches:
            messagebox.showwarning("没有素材", "请先搜索素材")
            return
        current_rules = self.rules

        order_number = self.order_var.get().strip()
        material_root = self.material_root_var.get().strip()
        if (
            order_number != self.last_search_order
            or material_root != self.last_material_root
            or self._rule_signature(current_rules) != self.last_rule_signature
        ):
            messagebox.showwarning(_STALE_RESULTS_TITLE, _STALE_RESULTS_MESSAGE)
            return

        selected_matches = self._checked_result_matches()
        if not selected_matches:
            messagebox.showwarning("未选择素材", "请勾选要导入的素材")
            return

        if has_blocked_matches(selected_matches):
            messagebox.showwarning("无法导入", "勾选的素材里有不支持的文件类型（无法导入），请取消勾选后重试")
            return

        profile = self._active_profile()
        if profile is None:
            messagebox.showwarning("未配置雕刻软件", "请先点「设置」添加一个雕刻软件")
            return

        lines = [f"订单号: {order_number}", ""]
        for match in selected_matches:
            rule = match.rule
            if rule is None:
                lines.append(f"{match.material.path} [{match.material.file_type.value}]")
            else:
                lines.append(f"{match.material.path} [{match.material.file_type.value}] -> 规则: {rule.keyword}")
        if not messagebox.askokcancel("确认导入", "\n".join(lines)):
            return

        try:
            settings = Settings(
                material_root=material_root,
                rules=current_rules,
                profiles=list(self.profiles),
                active_profile=profile.name,
                always_on_top=self.always_on_top_var.get(),
                auto_center=self.auto_center_var.get(),
            )
            save_settings(DEFAULT_CONFIG_PATH, settings)
            self.settings = settings
            actions = build_import_actions(selected_matches, profile.vector_hotkey, profile.bitmap_hotkey)
            automation = EzcadAutomation(profile.exe_path)
            automation.ensure_started()
            automation.import_files(actions, auto_center=self.auto_center_var.get())
        except EngravingWindowNotFound as exc:
            messagebox.showwarning(
                "未检测到雕刻软件",
                f"未检测到雕刻软件窗口，请先手动打开「{profile.name}」后，再点「导入」。\n\n程序位置：{exc.exe_path}",
            )
            return
        except Exception as exc:  # Keep operator-visible failures at the GUI boundary.
            messagebox.showerror("导入失败", str(exc))
            return
        # On success, leave the engraving software in front: no modal popup, just
        # a quiet status note the operator sees when they come back.
        self.status_label.configure(
            text=f"✓ 已导入 {len(selected_matches)} 个素材到雕刻软件", text_color=_GREEN
        )

    # ----- profiles -----------------------------------------------------
    def _active_profile(self) -> EngravingProfile | None:
        name = self.active_profile_var.get()
        for profile in self.profiles:
            if profile.name == name:
                return profile
        return self.profiles[0] if self.profiles else None

    def _refresh_profile_combo(self) -> None:
        names = [profile.name for profile in self.profiles]
        if self.profile_combo is not None and self.profile_combo.winfo_exists():
            self.profile_combo.configure(values=names or [""])
        active = self._active_profile()
        if active is None:
            self.active_profile_var.set("")
            self.profile_path_var.set("")
            return
        self.active_profile_var.set(active.name)
        self.profile_path_var.set(active.exe_path)

    def _on_profile_selected(self, _choice: str | None = None) -> None:
        active = self._active_profile()
        self.profile_path_var.set(active.exe_path if active else "")
        self._persist_software_settings()

    def _persist_software_settings(self) -> None:
        settings = Settings(
            material_root=self.material_root_var.get().strip(),
            rules=list(self.rules),
            profiles=list(self.profiles),
            active_profile=self.active_profile_var.get(),
            always_on_top=self.always_on_top_var.get(),
            auto_center=self.auto_center_var.get(),
        )
        save_settings(DEFAULT_CONFIG_PATH, settings)
        self.settings = settings

    def choose_material_root(self, parent: tk.Misc | None = None) -> None:
        current = self.material_root_var.get().strip()
        initial_dir = current if current and Path(current).exists() else str(Path.home())
        selected = filedialog.askdirectory(initialdir=initial_dir, parent=parent or self.root)
        if selected:
            self.material_root_var.set(selected)

    @staticmethod
    def _profile_from_form(
        name: str, exe_path: str, vector_hotkey: str, bitmap_hotkey: str,
        existing: EngravingProfile | None, profiles: list[EngravingProfile],
    ) -> EngravingProfile:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("名称不能为空")
        clean_path = exe_path.strip()
        if not clean_path:
            raise ValueError("程序路径不能为空")
        for other in profiles:
            if other is not existing and other.name == clean_name:
                raise ValueError(f"已存在同名软件「{clean_name}」")
        vector = vector_hotkey.strip()
        bitmap = bitmap_hotkey.strip()
        try:
            parse_hotkey(vector)
            parse_hotkey(bitmap)
        except ValueError as exc:
            raise ValueError(f"快捷键无效：{exc}") from exc
        return EngravingProfile(name=clean_name, exe_path=clean_path, vector_hotkey=vector, bitmap_hotkey=bitmap)

    # ----- settings dialog ---------------------------------------------
    def open_settings(self) -> None:
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("设置")
        dialog.transient(self.root)
        dialog.geometry("460x520")
        dialog.grid_columnconfigure(0, weight=1)
        dialog.grid_rowconfigure(2, weight=1)
        dialog.after(50, dialog.grab_set)  # grab after the window is mapped (CTkToplevel quirk)

        # 素材目录
        mat = ctk.CTkFrame(dialog)
        mat.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))
        mat.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(mat, text="素材目录", anchor="w").grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(8, 2))
        ctk.CTkEntry(mat, textvariable=self.material_root_var).grid(row=1, column=0, sticky="ew", padx=(10, 6), pady=(0, 10))
        ctk.CTkButton(mat, text="选择", width=64, command=lambda: self.choose_material_root(dialog)).grid(
            row=1, column=1, padx=(0, 10), pady=(0, 10)
        )

        # 雕刻程序
        prog = ctk.CTkFrame(dialog)
        prog.grid(row=1, column=0, sticky="ew", padx=10, pady=6)
        prog.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(prog, text="雕刻程序", anchor="w").grid(row=0, column=0, columnspan=3, sticky="w", padx=10, pady=(8, 2))
        ctk.CTkLabel(prog, text="当前").grid(row=1, column=0, padx=(10, 6), pady=(0, 10))
        self.profile_combo = ctk.CTkOptionMenu(
            prog, variable=self.active_profile_var, values=[p.name for p in self.profiles] or [""],
            command=lambda _c: self._on_profile_selected(),
        )
        self.profile_combo.grid(row=1, column=1, sticky="ew", pady=(0, 10))
        manage = ctk.CTkFrame(prog, fg_color="transparent")
        manage.grid(row=1, column=2, padx=(6, 10), pady=(0, 10))
        ctk.CTkButton(manage, text="新增", width=52, command=lambda: self._edit_profile(dialog, None)).pack(side="left")
        ctk.CTkButton(manage, text="编辑", width=52, command=lambda: self._edit_profile(dialog, self._active_profile())).pack(side="left", padx=4)
        ctk.CTkButton(manage, text="删除", width=52, command=lambda: self._delete_profile(dialog)).pack(side="left")
        ctk.CTkCheckBox(
            prog, text="导入后自动放到原点（居中）", variable=self.auto_center_var,
            command=self._persist_software_settings,
        ).grid(row=2, column=0, columnspan=3, sticky="w", padx=10, pady=(2, 10))

        # 关键词规则
        rules_box = ctk.CTkFrame(dialog)
        rules_box.grid(row=2, column=0, sticky="nsew", padx=10, pady=6)
        rules_box.grid_columnconfigure(0, weight=1)
        rules_box.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(rules_box, text="关键词规则（可选，不影响摆放）", anchor="w").grid(
            row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(8, 2)
        )
        rules_list = ctk.CTkScrollableFrame(rules_box, fg_color=("#f2f2f2", "#2b2b2b"))
        rules_list.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=10)
        rules_list.grid_columnconfigure(0, weight=1)

        def reload_rules() -> None:
            for child in rules_list.winfo_children():
                child.destroy()
            for index, rule in enumerate(self.rules):
                line = ctk.CTkFrame(rules_list, fg_color="transparent")
                line.grid(sticky="ew", pady=2)
                line.grid_columnconfigure(0, weight=1)
                text = rule.keyword + (f"  —  {rule.note}" if rule.note else "")
                ctk.CTkLabel(line, text=text, anchor="w").grid(row=0, column=0, sticky="w", padx=(4, 6))
                ctk.CTkButton(line, text="编辑", width=46, fg_color="transparent", border_width=1,
                              text_color=_GHOST_TEXT, command=lambda i=index: edit_rule(i)).grid(row=0, column=1, padx=2)
                ctk.CTkButton(line, text="删除", width=46, fg_color="transparent", border_width=1,
                              text_color=_GHOST_TEXT, command=lambda i=index: delete_rule(i)).grid(row=0, column=2, padx=(2, 4))

        def add_rule() -> None:
            rule = self._rule_form_dialog(dialog, None)
            if rule is not None:
                self.rules.append(rule)
                self._commit_rules_change(reload_rules)

        def edit_rule(index: int) -> None:
            rule = self._rule_form_dialog(dialog, self.rules[index])
            if rule is not None:
                self.rules[index] = rule
                self._commit_rules_change(reload_rules)

        def delete_rule(index: int) -> None:
            self.rules.pop(index)
            self._commit_rules_change(reload_rules)

        ctk.CTkButton(rules_box, text="新增规则", width=84, command=add_rule).grid(
            row=2, column=0, sticky="w", padx=10, pady=8
        )
        reload_rules()
        self._refresh_profile_combo()

        def on_close() -> None:
            self._persist_software_settings()
            self.profile_combo = None
            dialog.destroy()

        ctk.CTkButton(dialog, text="关闭", width=80, command=on_close).grid(row=3, column=0, sticky="e", padx=10, pady=(4, 10))
        dialog.protocol("WM_DELETE_WINDOW", on_close)

    def _commit_rules_change(self, reload_rules) -> None:
        self.last_rule_signature = self._rule_signature(self.rules)
        self._persist_software_settings()
        reload_rules()
        if self.materials:
            self.matches = apply_layout_rules(self.materials, self.rules)
            self._refresh_results()
            self._update_search_status()

    def _edit_profile(self, parent: tk.Misc, existing: EngravingProfile | None) -> None:
        if existing is None and not self.profiles:
            existing = None
        profile = self._profile_form_dialog(parent, existing)
        if profile is None:
            return
        was_active = existing is not None and existing.name == self.active_profile_var.get()
        if existing is None:
            self.profiles.append(profile)
            self.active_profile_var.set(profile.name)
        else:
            self.profiles[self.profiles.index(existing)] = profile
            if was_active:
                self.active_profile_var.set(profile.name)
        self._refresh_profile_combo()
        self._persist_software_settings()

    def _delete_profile(self, parent: tk.Misc) -> None:
        active = self._active_profile()
        if active is None:
            return
        self.profiles.remove(active)
        self.active_profile_var.set(self.profiles[0].name if self.profiles else "")
        self._refresh_profile_combo()
        self._persist_software_settings()

    def _profile_form_dialog(self, parent: tk.Misc, existing: EngravingProfile | None) -> EngravingProfile | None:
        dialog = ctk.CTkToplevel(parent)
        dialog.title("编辑雕刻软件" if existing else "新增雕刻软件")
        dialog.transient(parent)
        dialog.geometry("420x300")
        dialog.grid_columnconfigure(1, weight=1)
        dialog.after(50, dialog.grab_set)

        name_var = tk.StringVar(master=dialog, value=existing.name if existing else "")
        path_var = tk.StringVar(master=dialog, value=existing.exe_path if existing else "")
        vector_var = tk.StringVar(master=dialog, value=existing.vector_hotkey if existing else "ctrl+b")
        bitmap_var = tk.StringVar(master=dialog, value=existing.bitmap_hotkey if existing else "ctrl+w")

        ctk.CTkLabel(dialog, text="名称").grid(row=0, column=0, sticky="w", padx=10, pady=6)
        ctk.CTkEntry(dialog, textvariable=name_var).grid(row=0, column=1, columnspan=2, sticky="ew", padx=10, pady=6)
        ctk.CTkLabel(dialog, text="程序路径").grid(row=1, column=0, sticky="w", padx=10, pady=6)
        ctk.CTkEntry(dialog, textvariable=path_var).grid(row=1, column=1, sticky="ew", padx=(10, 6), pady=6)

        def browse() -> None:
            current = path_var.get().strip()
            initial_dir = str(Path(current).parent) if current else str(Path.home())
            selected = filedialog.askopenfilename(
                parent=dialog, initialdir=initial_dir,
                filetypes=(("可执行程序", "*.exe"), ("所有文件", "*.*")),
            )
            if selected:
                path_var.set(selected)

        ctk.CTkButton(dialog, text="浏览", width=60, command=browse).grid(row=1, column=2, padx=(0, 10), pady=6)
        ctk.CTkLabel(dialog, text="矢量快捷键").grid(row=2, column=0, sticky="w", padx=10, pady=6)
        ctk.CTkEntry(dialog, textvariable=vector_var).grid(row=2, column=1, columnspan=2, sticky="ew", padx=10, pady=6)
        ctk.CTkLabel(dialog, text="位图快捷键").grid(row=3, column=0, sticky="w", padx=10, pady=6)
        ctk.CTkEntry(dialog, textvariable=bitmap_var).grid(row=3, column=1, columnspan=2, sticky="ew", padx=10, pady=6)
        ctk.CTkLabel(dialog, text="格式如 ctrl+b、ctrl+shift+i、f3", text_color=("gray35", "gray65")).grid(
            row=4, column=0, columnspan=3, sticky="w", padx=10
        )

        result: dict[str, EngravingProfile] = {}

        def submit() -> None:
            try:
                profile = self._profile_from_form(
                    name_var.get(), path_var.get(), vector_var.get(), bitmap_var.get(), existing, self.profiles
                )
            except ValueError as exc:
                messagebox.showwarning("配置无效", str(exc), parent=dialog)
                return
            result["profile"] = profile
            dialog.destroy()

        actions = ctk.CTkFrame(dialog, fg_color="transparent")
        actions.grid(row=5, column=0, columnspan=3, sticky="e", padx=10, pady=10)
        ctk.CTkButton(actions, text="确定", width=70, command=submit).pack(side="left")
        ctk.CTkButton(actions, text="取消", width=70, fg_color="transparent", border_width=1,
                      text_color=_GHOST_TEXT, command=dialog.destroy).pack(side="left", padx=6)

        dialog.wait_window()
        return result.get("profile")

    def _rule_form_dialog(self, parent: tk.Misc, existing: LayoutRule | None) -> LayoutRule | None:
        dialog = ctk.CTkToplevel(parent)
        dialog.title("编辑规则" if existing else "新增规则")
        dialog.transient(parent)
        dialog.geometry("400x220")
        dialog.grid_columnconfigure(1, weight=1)
        dialog.after(50, dialog.grab_set)

        keyword_var = tk.StringVar(master=dialog, value=existing.keyword if existing else "")
        note_var = tk.StringVar(master=dialog, value=existing.note if existing else "")
        ctk.CTkLabel(dialog, text="关键字").grid(row=0, column=0, sticky="w", padx=10, pady=8)
        keyword_entry = ctk.CTkEntry(dialog, textvariable=keyword_var)
        keyword_entry.grid(row=0, column=1, sticky="ew", padx=10, pady=8)
        keyword_entry.focus_set()
        ctk.CTkLabel(dialog, text="备注").grid(row=1, column=0, sticky="w", padx=10, pady=8)
        ctk.CTkEntry(dialog, textvariable=note_var).grid(row=1, column=1, sticky="ew", padx=10, pady=8)
        ctk.CTkLabel(dialog, text="关键字出现在文件名中即匹配（如 front / back）", text_color=("gray35", "gray65")).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=10
        )

        result: dict[str, LayoutRule] = {}

        def submit() -> None:
            keyword = keyword_var.get().strip()
            if not keyword:
                messagebox.showwarning("规则无效", "规则关键词不能为空", parent=dialog)
                return
            result["rule"] = LayoutRule(
                keyword=keyword, x=0.0, y=0.0, width=0.0, height=0.0, rotation=0.0, note=note_var.get().strip()
            )
            dialog.destroy()

        actions = ctk.CTkFrame(dialog, fg_color="transparent")
        actions.grid(row=3, column=0, columnspan=2, sticky="e", padx=10, pady=10)
        ctk.CTkButton(actions, text="确定", width=70, command=submit).pack(side="left")
        ctk.CTkButton(actions, text="取消", width=70, fg_color="transparent", border_width=1,
                      text_color=_GHOST_TEXT, command=dialog.destroy).pack(side="left", padx=6)

        dialog.wait_window()
        return result.get("rule")

    @staticmethod
    def _rule_signature(rules: list[LayoutRule]) -> RuleSignature:
        return tuple(
            (rule.keyword, rule.x, rule.y, rule.width, rule.height, rule.rotation, rule.note)
            for rule in rules
        )
