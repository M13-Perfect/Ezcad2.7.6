from __future__ import annotations

import datetime
from collections import Counter
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    from PIL import Image, ImageTk
except ImportError:  # Preview degrades to text-only when Pillow is missing.
    Image = None
    ImageTk = None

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


_STALE_RESULTS_TITLE = "\u641c\u7d22\u7ed3\u679c\u5df2\u8fc7\u671f"
_STALE_RESULTS_MESSAGE = "\u8bf7\u91cd\u65b0\u641c\u7d22\u7d20\u6750"
_CHECKED = "\u2611"
_UNCHECKED = "\u2610"
_PREVIEW_MAX_SIZE = (280, 280)
_PREVIEW_SIBLING_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp")
RuleSignature = tuple[tuple[str, float, float, float, float, float, str], ...]


class AutoLayoutApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("EZCAD Auto Layout")
        self.settings = load_settings(DEFAULT_CONFIG_PATH)
        self.matches: list[LayoutMatch] = []
        self.materials: list[MaterialFile] = []
        self.checked_items: set[str] = set()
        self.last_search_order = ""
        self.last_material_root = ""
        self.last_rule_signature: RuleSignature = ()
        self._preview_photo = None

        self.profiles: list[EngravingProfile] = list(self.settings.profiles)
        active = self.settings.active
        self.order_var = tk.StringVar(master=root)
        self.material_root_var = tk.StringVar(master=root, value=self.settings.material_root)
        self.active_profile_var = tk.StringVar(master=root, value=active.name if active else "")
        self.profile_path_var = tk.StringVar(master=root, value=active.exe_path if active else "")

        self._build_ui()
        self._load_rules_to_table()
        self._refresh_profile_combo()

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        container = ttk.Frame(self.root, padding=8)
        container.grid(row=0, column=0, sticky="nsew")
        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1)

        form = ttk.Frame(container)
        form.grid(row=0, column=0, sticky="ew")
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="订单号").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        self.order_entry = ttk.Entry(form, textvariable=self.order_var, width=32)
        self.order_entry.grid(row=0, column=1, sticky="ew", pady=2)
        self.order_entry.bind("<Return>", self._search_from_order_entry)
        self.order_entry.bind("<KP_Enter>", self._search_from_order_entry)
        self.order_entry.focus_set()
        self.search_button = ttk.Button(form, text="搜索", command=self.search_materials)
        self.search_button.grid(row=0, column=2, sticky="ew", padx=(6, 0), pady=2)

        ttk.Label(form, text="素材目录").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(form, textvariable=self.material_root_var).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Button(form, text="选择", command=self.choose_material_root).grid(
            row=1,
            column=2,
            sticky="ew",
            padx=(6, 0),
            pady=2,
        )

        ttk.Label(form, text="雕刻程序").grid(row=2, column=0, sticky="w", padx=(0, 6), pady=2)
        self.profile_combo = ttk.Combobox(
            form,
            textvariable=self.active_profile_var,
            state="readonly",
        )
        self.profile_combo.grid(row=2, column=1, sticky="ew", pady=2)
        self.profile_combo.bind("<<ComboboxSelected>>", self._on_profile_selected)
        ttk.Button(form, text="设置", command=self.open_software_settings).grid(
            row=2,
            column=2,
            sticky="ew",
            padx=(6, 0),
            pady=2,
        )
        ttk.Label(form, textvariable=self.profile_path_var, foreground="#666666").grid(
            row=3, column=1, columnspan=2, sticky="w"
        )

        actions = ttk.Frame(container)
        actions.grid(row=1, column=0, sticky="ew", pady=(8, 8))
        ttk.Button(actions, text="保存规则", command=self.save_rules).pack(side="left")
        ttk.Button(actions, text="导入", command=self.confirm_and_import).pack(side="left", padx=(6, 0))
        self.status_label = ttk.Label(actions, text="")
        self.status_label.pack(side="left", padx=(12, 0))

        panes = ttk.PanedWindow(container, orient=tk.VERTICAL)
        panes.grid(row=2, column=0, sticky="nsew")

        self.results_split = ttk.PanedWindow(panes, orient=tk.HORIZONTAL)
        results_split = self.results_split
        self._preview_sash_placed = False
        results_split.bind("<Map>", self._place_preview_sash, add="+")

        results_frame = ttk.Frame(results_split)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)
        self.results_tree = ttk.Treeview(
            results_frame,
            columns=("import", "type", "rule", "x", "y", "width", "height", "rotation", "status", "name", "folder"),
            show="headings",
            selectmode="browse",
            height=12,
        )
        self._configure_tree(
            self.results_tree,
            {
                "import": ("导入", 50),
                "type": ("类型", 70),
                "rule": ("规则", 90),
                "x": ("X", 60),
                "y": ("Y", 60),
                "width": ("宽", 60),
                "height": ("高", 60),
                "rotation": ("旋转", 60),
                "status": ("状态", 90),
                "name": ("文件名", 180),
                "folder": ("目录", 240),
            },
        )
        self.results_tree.column("import", anchor="center", stretch=False)
        self.results_tree.tag_configure("duplicate", background="#fff0b3")
        self.results_tree.grid(row=0, column=0, sticky="nsew")
        self.results_tree.bind("<Button-1>", self._on_results_click)
        self.results_tree.bind("<<TreeviewSelect>>", self._update_preview)
        results_scroll = ttk.Scrollbar(results_frame, orient=tk.VERTICAL, command=self.results_tree.yview)
        results_scroll.grid(row=0, column=1, sticky="ns")
        self.results_tree.configure(yscrollcommand=results_scroll.set)
        results_split.add(results_frame, weight=3)

        preview_frame = ttk.Frame(results_split, padding=(8, 0, 0, 0), width=320)
        preview_frame.columnconfigure(0, weight=1)
        preview_frame.rowconfigure(1, weight=1)
        ttk.Label(preview_frame, text="预览").grid(row=0, column=0, sticky="w")
        self.preview_image_label = ttk.Label(preview_frame, anchor="center", text="点击文件查看预览")
        self.preview_image_label.grid(row=1, column=0, sticky="nsew", pady=(4, 4))
        self.preview_info_label = ttk.Label(preview_frame, justify="left", wraplength=300)
        self.preview_info_label.grid(row=2, column=0, sticky="ew")
        results_split.add(preview_frame, weight=1)

        panes.add(results_split, weight=2)

        rules_panel = ttk.Frame(panes)
        rules_panel.columnconfigure(0, weight=1)
        rules_panel.rowconfigure(0, weight=1)
        self.rules_tree = ttk.Treeview(
            rules_panel,
            columns=("keyword", "x", "y", "width", "height", "rotation", "note"),
            show="headings",
            height=8,
        )
        self._configure_tree(
            self.rules_tree,
            {
                "keyword": ("关键字", 140),
                "x": ("X", 80),
                "y": ("Y", 80),
                "width": ("宽", 80),
                "height": ("高", 80),
                "rotation": ("旋转", 80),
                "note": ("备注", 260),
            },
        )
        self.rules_tree.grid(row=0, column=0, sticky="nsew")
        self.rules_tree.bind("<Double-1>", self._on_rule_double_click)
        rules_scroll = ttk.Scrollbar(rules_panel, orient=tk.VERTICAL, command=self.rules_tree.yview)
        rules_scroll.grid(row=0, column=1, sticky="ns")
        self.rules_tree.configure(yscrollcommand=rules_scroll.set)

        rule_actions = ttk.Frame(rules_panel)
        rule_actions.grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Button(rule_actions, text="新增规则", command=self.add_rule_dialog).pack(side="left")
        ttk.Button(rule_actions, text="编辑规则", command=self.edit_selected_rule).pack(side="left", padx=(6, 0))
        ttk.Button(rule_actions, text="删除规则", command=self.delete_selected_rule).pack(side="left", padx=(6, 0))
        panes.add(rules_panel, weight=1)

    def _place_preview_sash(self, _event: tk.Event | None = None) -> None:
        # Give the preview pane a usable initial width; afterwards the user
        # can drag the sash freely.
        if self._preview_sash_placed:
            return
        self.results_split.update_idletasks()
        total = self.results_split.winfo_width()
        if total <= 480:
            return
        self._preview_sash_placed = True
        self.results_split.sashpos(0, total - 340)

    @staticmethod
    def _configure_tree(tree: ttk.Treeview, columns: dict[str, tuple[str, int]]) -> None:
        for column, (heading, width) in columns.items():
            tree.heading(column, text=heading)
            tree.column(column, width=width, minwidth=50, stretch=column in {"folder", "note"})

    def _search_from_order_entry(self, _event: tk.Event | None) -> str:
        self.search_materials()
        return "break"

    def choose_material_root(self) -> None:
        current = self.material_root_var.get().strip()
        initial_dir = current if current and Path(current).exists() else str(Path.home())
        selected = filedialog.askdirectory(initialdir=initial_dir)
        if selected:
            self.material_root_var.set(selected)

    def _active_profile(self) -> EngravingProfile | None:
        name = self.active_profile_var.get()
        for profile in self.profiles:
            if profile.name == name:
                return profile
        return self.profiles[0] if self.profiles else None

    def _refresh_profile_combo(self) -> None:
        names = [profile.name for profile in self.profiles]
        self.profile_combo.configure(values=names)
        active = self._active_profile()
        if active is None:
            self.active_profile_var.set("")
            self.profile_path_var.set("")
            return
        self.active_profile_var.set(active.name)
        self.profile_path_var.set(active.exe_path)

    def _on_profile_selected(self, _event: tk.Event | None = None) -> None:
        active = self._active_profile()
        self.profile_path_var.set(active.exe_path if active else "")
        self._persist_software_settings()

    def _persist_software_settings(self) -> None:
        # Persist program/material config without touching the rule table, so a
        # half-edited rule never blocks saving the chosen engraving software.
        try:
            current_rules = self._rules_from_table()
        except ValueError:
            current_rules = list(self.settings.rules)
        settings = Settings(
            material_root=self.material_root_var.get().strip(),
            rules=current_rules,
            profiles=list(self.profiles),
            active_profile=self.active_profile_var.get(),
        )
        save_settings(DEFAULT_CONFIG_PATH, settings)
        self.settings = settings

    def open_software_settings(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("雕刻软件设置")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.columnconfigure(0, weight=1)
        dialog.rowconfigure(0, weight=1)

        tree = ttk.Treeview(
            dialog,
            columns=("name", "path", "vector", "bitmap"),
            show="headings",
            height=8,
        )
        for column, (heading, width) in {
            "name": ("名称", 120),
            "path": ("程序路径", 320),
            "vector": ("矢量快捷键", 100),
            "bitmap": ("位图快捷键", 100),
        }.items():
            tree.heading(column, text=heading)
            tree.column(column, width=width, stretch=column == "path")
        tree.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

        def reload_tree() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for index, profile in enumerate(self.profiles):
                tree.insert(
                    "",
                    tk.END,
                    iid=str(index),
                    values=(profile.name, profile.exe_path, profile.vector_hotkey, profile.bitmap_hotkey),
                )

        def selected_index() -> int | None:
            selection = tree.selection()
            return int(selection[0]) if selection else None

        def add_profile() -> None:
            profile = self._profile_form_dialog(dialog, None)
            if profile is None:
                return
            self.profiles.append(profile)
            self.active_profile_var.set(profile.name)
            self._commit_software_change(reload_tree)

        def edit_profile() -> None:
            index = selected_index()
            if index is None:
                messagebox.showwarning("未选择软件", "请选择要编辑的软件", parent=dialog)
                return
            profile = self._profile_form_dialog(dialog, self.profiles[index])
            if profile is None:
                return
            was_active = self.profiles[index].name == self.active_profile_var.get()
            self.profiles[index] = profile
            if was_active:
                self.active_profile_var.set(profile.name)
            self._commit_software_change(reload_tree)

        def delete_profile() -> None:
            index = selected_index()
            if index is None:
                messagebox.showwarning("未选择软件", "请选择要删除的软件", parent=dialog)
                return
            removed = self.profiles.pop(index)
            if removed.name == self.active_profile_var.get():
                self.active_profile_var.set(self.profiles[0].name if self.profiles else "")
            self._commit_software_change(reload_tree)

        buttons = ttk.Frame(dialog)
        buttons.grid(row=1, column=0, sticky="w", padx=8, pady=(0, 8))
        ttk.Button(buttons, text="新增", command=add_profile).pack(side="left")
        ttk.Button(buttons, text="编辑", command=edit_profile).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="删除", command=delete_profile).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="关闭", command=dialog.destroy).pack(side="left", padx=(6, 0))

        reload_tree()

    def _commit_software_change(self, reload_tree) -> None:
        self._refresh_profile_combo()
        self._persist_software_settings()
        reload_tree()

    def _profile_form_dialog(
        self, parent: tk.Misc, existing: EngravingProfile | None
    ) -> EngravingProfile | None:
        dialog = tk.Toplevel(parent)
        dialog.title("编辑雕刻软件" if existing else "新增雕刻软件")
        dialog.transient(parent)
        dialog.grab_set()
        dialog.columnconfigure(1, weight=1)

        name_var = tk.StringVar(master=dialog, value=existing.name if existing else "")
        path_var = tk.StringVar(master=dialog, value=existing.exe_path if existing else "")
        vector_var = tk.StringVar(master=dialog, value=existing.vector_hotkey if existing else "ctrl+b")
        bitmap_var = tk.StringVar(master=dialog, value=existing.bitmap_hotkey if existing else "ctrl+w")

        ttk.Label(dialog, text="名称").grid(row=0, column=0, sticky="w", padx=8, pady=3)
        ttk.Entry(dialog, textvariable=name_var).grid(row=0, column=1, columnspan=2, sticky="ew", padx=8, pady=3)
        ttk.Label(dialog, text="程序路径").grid(row=1, column=0, sticky="w", padx=8, pady=3)
        ttk.Entry(dialog, textvariable=path_var).grid(row=1, column=1, sticky="ew", padx=8, pady=3)

        def browse() -> None:
            current = path_var.get().strip()
            initial_dir = str(Path(current).parent) if current else str(Path.home())
            selected = filedialog.askopenfilename(
                parent=dialog,
                initialdir=initial_dir,
                filetypes=(("可执行程序", "*.exe"), ("所有文件", "*.*")),
            )
            if selected:
                path_var.set(selected)

        ttk.Button(dialog, text="浏览", command=browse).grid(row=1, column=2, sticky="ew", padx=8, pady=3)
        ttk.Label(dialog, text="矢量导入快捷键").grid(row=2, column=0, sticky="w", padx=8, pady=3)
        ttk.Entry(dialog, textvariable=vector_var).grid(row=2, column=1, columnspan=2, sticky="ew", padx=8, pady=3)
        ttk.Label(dialog, text="位图导入快捷键").grid(row=3, column=0, sticky="w", padx=8, pady=3)
        ttk.Entry(dialog, textvariable=bitmap_var).grid(row=3, column=1, columnspan=2, sticky="ew", padx=8, pady=3)
        ttk.Label(dialog, text="快捷键格式如 ctrl+b、ctrl+shift+i、f3", foreground="#666666").grid(
            row=4, column=0, columnspan=3, sticky="w", padx=8
        )

        result: dict[str, EngravingProfile] = {}

        def submit() -> None:
            try:
                profile = self._profile_from_form(
                    name_var.get(), path_var.get(), vector_var.get(), bitmap_var.get(), existing
                )
            except ValueError as exc:
                messagebox.showwarning("配置无效", str(exc), parent=dialog)
                return
            result["profile"] = profile
            dialog.destroy()

        actions = ttk.Frame(dialog)
        actions.grid(row=5, column=0, columnspan=3, sticky="e", padx=8, pady=(8, 8))
        ttk.Button(actions, text="确定", command=submit).pack(side="left")
        ttk.Button(actions, text="取消", command=dialog.destroy).pack(side="left", padx=(6, 0))

        dialog.wait_window()
        return result.get("profile")

    def _profile_from_form(
        self,
        name: str,
        exe_path: str,
        vector_hotkey: str,
        bitmap_hotkey: str,
        existing: EngravingProfile | None,
    ) -> EngravingProfile:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("名称不能为空")
        clean_path = exe_path.strip()
        if not clean_path:
            raise ValueError("程序路径不能为空")
        for other in self.profiles:
            if other is not existing and other.name == clean_name:
                raise ValueError(f"已存在同名软件「{clean_name}」")
        vector = vector_hotkey.strip()
        bitmap = bitmap_hotkey.strip()
        try:
            parse_hotkey(vector)
            parse_hotkey(bitmap)
        except ValueError as exc:
            raise ValueError(f"快捷键无效：{exc}") from exc
        return EngravingProfile(
            name=clean_name,
            exe_path=clean_path,
            vector_hotkey=vector,
            bitmap_hotkey=bitmap,
        )

    def _load_rules_to_table(self) -> None:
        for item in self.rules_tree.get_children():
            self.rules_tree.delete(item)
        for rule in self.settings.rules:
            self.rules_tree.insert(
                "",
                tk.END,
                values=(
                    rule.keyword,
                    self._format_number(rule.x),
                    self._format_number(rule.y),
                    self._format_number(rule.width),
                    self._format_number(rule.height),
                    self._format_number(rule.rotation),
                    rule.note,
                ),
            )

    def _rules_from_table(self) -> list[LayoutRule]:
        rules: list[LayoutRule] = []
        for item in self.rules_tree.get_children():
            keyword, x, y, width, height, rotation, note = self.rules_tree.item(item, "values")
            rules.append(self._rule_from_values(keyword, x, y, width, height, rotation, note))
        return rules

    def search_materials(self) -> None:
        order_number = self.order_var.get().strip()
        if not order_number:
            messagebox.showwarning("缺少订单号", "请输入订单号")
            return

        try:
            rules = self._rules_from_table()
        except ValueError as exc:
            messagebox.showwarning("规则无效", str(exc))
            return

        material_root = self.material_root_var.get().strip()
        materials = find_materials(material_root, order_number)
        self.materials = materials
        self.matches = apply_layout_rules(materials, rules)
        self.last_search_order = order_number
        self.last_material_root = material_root
        self.last_rule_signature = self._rule_signature(rules)
        self._refresh_results()
        self._update_search_status()
        if not self.matches:
            messagebox.showinfo("未找到素材", "没有找到匹配素材")
        # Select the leftover order number so the next scan overwrites it.
        self.order_entry.select_range(0, tk.END)
        self.order_entry.icursor(tk.END)
        self.order_entry.focus_set()

    def _update_search_status(self) -> None:
        if not self.matches:
            self.status_label.configure(text="")
            return
        try:
            rules = self._rules_from_table()
        except ValueError:
            return
        matched = {match.rule.keyword for match in self.matches if match.rule is not None}
        missing: list[str] = []
        seen: set[str] = set()
        for rule in rules:
            if rule.keyword not in matched and rule.keyword not in seen:
                missing.append(rule.keyword)
                seen.add(rule.keyword)
        count = len(self.matches)
        if missing:
            self.status_label.configure(
                text=f"⚠ 找到 {count} 个素材，但规则【{'、'.join(missing)}】未匹配到素材，请确认是否漏件",
                foreground="#c00000",
            )
        else:
            self.status_label.configure(text=f"已找到 {count} 个素材", foreground="#1a7f37")

    def _refresh_results(self) -> None:
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.checked_items = set()
        name_counts = Counter(Path(match.material.path).name.lower() for match in self.matches)
        first_ready_checked = False
        for index, match in enumerate(self.matches):
            rule = match.rule
            path = Path(match.material.path)
            item_id = f"match-{index}"
            # Default to importing only the first ready file; the operator ticks
            # any additional files they actually need.
            checked = not first_ready_checked and match.status == "ready"
            if checked:
                self.checked_items.add(item_id)
                first_ready_checked = True
            extension = path.suffix.lower().lstrip(".")
            type_label = extension or match.material.file_type.value
            tags = ("duplicate",) if name_counts[path.name.lower()] > 1 else ()
            values = (
                _CHECKED if checked else _UNCHECKED,
                type_label,
                rule.keyword if rule else "",
                self._format_number(rule.x) if rule else "",
                self._format_number(rule.y) if rule else "",
                self._format_number(rule.width) if rule else "",
                self._format_number(rule.height) if rule else "",
                self._format_number(rule.rotation) if rule else "",
                match.status,
                path.name,
                str(path.parent),
            )
            self.results_tree.insert("", tk.END, iid=item_id, values=values, tags=tags)
        self._update_preview()

    def _on_results_click(self, event: tk.Event) -> str | None:
        if self.results_tree.identify_region(event.x, event.y) != "cell":
            return None
        if self.results_tree.identify_column(event.x) != "#1":
            return None
        item = self.results_tree.identify_row(event.y)
        if not item:
            return None
        self._toggle_import_check(item)
        return "break"

    def _toggle_import_check(self, item: str) -> None:
        if item in self.checked_items:
            self.checked_items.discard(item)
            self.results_tree.set(item, "import", _UNCHECKED)
        else:
            self.checked_items.add(item)
            self.results_tree.set(item, "import", _CHECKED)

    def _update_preview(self, _event: tk.Event | None = None) -> None:
        match = self._selected_preview_match()
        if match is None:
            self._preview_photo = None
            self.preview_image_label.configure(image="", text="点击文件查看预览")
            self.preview_info_label.configure(text="")
            return
        path = Path(match.material.path)
        self.preview_info_label.configure(text=self._preview_info_text(path))
        source = self._resolve_preview_source(path, match.material.file_type)
        if source is None:
            self._set_preview_image(None, "无预览")
            return
        if Image is None or ImageTk is None:
            self._set_preview_image(None, "未安装 Pillow，无法显示图片")
            return
        try:
            with Image.open(source) as image:
                image.thumbnail(_PREVIEW_MAX_SIZE)
                photo = ImageTk.PhotoImage(image)
        except Exception as exc:
            self._set_preview_image(None, f"预览失败: {exc}")
            return
        caption = "" if source == path else f"预览来源: {source.name}"
        self._set_preview_image(photo, caption)

    def _selected_preview_match(self) -> LayoutMatch | None:
        selection = self.results_tree.selection()
        if not selection:
            return None
        try:
            match_index = int(str(selection[0]).removeprefix("match-"))
        except ValueError:
            return None
        if not 0 <= match_index < len(self.matches):
            return None
        return self.matches[match_index]

    def _set_preview_image(self, photo: object, caption: str) -> None:
        self._preview_photo = photo
        if photo is None:
            self.preview_image_label.configure(image="", text=caption)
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

    def add_rule_dialog(self) -> None:
        self._open_rule_dialog("新增规则", None)

    def edit_selected_rule(self) -> None:
        selected = self.rules_tree.selection()
        if not selected:
            messagebox.showwarning("未选择规则", "请选择要编辑的规则")
            return
        self._open_rule_dialog("编辑规则", selected[0])

    def _on_rule_double_click(self, event: tk.Event) -> None:
        item = self.rules_tree.identify_row(event.y)
        if item:
            self._open_rule_dialog("编辑规则", item)

    def _open_rule_dialog(self, title: str, item: str | None) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.columnconfigure(1, weight=1)

        defaults = ("", "0", "0", "10", "10", "0", "")
        if item is not None:
            defaults = self.rules_tree.item(item, "values")
        fields = {
            "keyword": ("关键字", str(defaults[0])),
            "x": ("X (mm)", str(defaults[1])),
            "y": ("Y (mm)", str(defaults[2])),
            "width": ("宽 (mm)", str(defaults[3])),
            "height": ("高 (mm)", str(defaults[4])),
            "rotation": ("旋转 (度)", str(defaults[5])),
            "note": ("备注", str(defaults[6])),
        }
        variables: dict[str, tk.StringVar] = {}
        for row, (key, (label, default)) in enumerate(fields.items()):
            ttk.Label(dialog, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=3)
            variable = tk.StringVar(master=dialog, value=default)
            variables[key] = variable
            ttk.Entry(dialog, textvariable=variable).grid(row=row, column=1, sticky="ew", padx=8, pady=3)

        buttons = ttk.Frame(dialog)
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", padx=8, pady=(8, 8))

        def submit() -> None:
            try:
                rule = self._rule_from_values(
                    variables["keyword"].get(),
                    variables["x"].get(),
                    variables["y"].get(),
                    variables["width"].get(),
                    variables["height"].get(),
                    variables["rotation"].get(),
                    variables["note"].get(),
                )
            except ValueError as exc:
                messagebox.showwarning("规则无效", str(exc), parent=dialog)
                return
            values = (
                rule.keyword,
                self._format_number(rule.x),
                self._format_number(rule.y),
                self._format_number(rule.width),
                self._format_number(rule.height),
                self._format_number(rule.rotation),
                rule.note,
            )
            if item is None:
                self.rules_tree.insert("", tk.END, values=values)
            else:
                self.rules_tree.item(item, values=values)
            dialog.destroy()
            self._on_rules_changed()

        ttk.Button(buttons, text="确定", command=submit).pack(side="left")
        ttk.Button(buttons, text="取消", command=dialog.destroy).pack(side="left", padx=(6, 0))

    def delete_selected_rule(self) -> None:
        selected = self.rules_tree.selection()
        if not selected:
            messagebox.showwarning("未选择规则", "请选择要删除的规则")
            return
        for item in selected:
            self.rules_tree.delete(item)
        self._on_rules_changed()

    def _on_rules_changed(self) -> None:
        # Re-apply rules to the in-memory materials so edits take effect
        # without re-scanning the disk, and keep the stale-check signature
        # in sync so imports are not blocked afterwards.
        try:
            rules = self._rules_from_table()
        except ValueError:
            return
        self.last_rule_signature = self._rule_signature(rules)
        if not self.materials:
            return
        self.matches = apply_layout_rules(self.materials, rules)
        self._refresh_results()
        self._update_search_status()

    def save_rules(self) -> None:
        try:
            settings = self._current_settings()
        except ValueError as exc:
            messagebox.showwarning("规则无效", str(exc))
            return
        save_settings(DEFAULT_CONFIG_PATH, settings)
        self.settings = settings
        messagebox.showinfo("已保存", "规则已保存")

    def confirm_and_import(self) -> None:
        if not self.matches:
            messagebox.showwarning("没有素材", "请先搜索素材")
            return
        try:
            current_rules = self._rules_from_table()
        except ValueError as exc:
            messagebox.showwarning("\u89c4\u5219\u65e0\u6548", str(exc))
            return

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
            messagebox.showwarning("无法导入", "存在未匹配规则或不支持的素材")
            return

        profile = self._active_profile()
        if profile is None:
            messagebox.showwarning("未配置雕刻软件", "请先点「设置」添加一个雕刻软件")
            return

        lines = [f"订单号: {order_number}", ""]
        for match in selected_matches:
            if match.rule is None:
                continue
            rule = match.rule
            lines.append(
                (
                    f"{match.material.path} [{match.material.file_type.value}] -> {rule.keyword} "
                    f"(x={self._format_number(rule.x)}, y={self._format_number(rule.y)}, "
                    f"width={self._format_number(rule.width)}, height={self._format_number(rule.height)}, "
                    f"rotation={self._format_number(rule.rotation)})"
                )
            )
        if not messagebox.askokcancel("确认导入", "\n".join(lines)):
            return

        try:
            settings = Settings(
                material_root=material_root,
                rules=current_rules,
                profiles=list(self.profiles),
                active_profile=profile.name,
            )
            save_settings(DEFAULT_CONFIG_PATH, settings)
            self.settings = settings
            actions = build_import_actions(
                selected_matches, profile.vector_hotkey, profile.bitmap_hotkey
            )
            automation = EzcadAutomation(profile.exe_path)
            automation.ensure_started()
            automation.import_files(actions)
        except EngravingWindowNotFound as exc:
            messagebox.showwarning(
                "未检测到雕刻软件",
                f"未检测到雕刻软件窗口，请先手动打开「{profile.name}」后，再点「导入」。\n\n程序位置：{exc.exe_path}",
            )
            return
        except Exception as exc:  # Keep operator-visible failures at the GUI boundary.
            messagebox.showerror("导入失败", str(exc))
            return
        # On success, leave the engraving software in the foreground showing the
        # result: no modal dialog (which would pull focus back to this app) —
        # just a quiet status note the operator sees when they return.
        self.status_label.configure(
            text=f"✓ 已导入 {len(selected_matches)} 个素材到雕刻软件",
            foreground="#1a7f37",
        )

    def _current_settings(self) -> Settings:
        return Settings(
            material_root=self.material_root_var.get().strip(),
            rules=self._rules_from_table(),
            profiles=list(self.profiles),
            active_profile=self.active_profile_var.get(),
        )

    def _checked_result_matches(self) -> list[LayoutMatch]:
        checked_matches: list[LayoutMatch] = []
        for item in self.results_tree.get_children():
            if item not in self.checked_items:
                continue
            try:
                match_index = int(str(item).removeprefix("match-"))
            except ValueError:
                continue
            if 0 <= match_index < len(self.matches):
                checked_matches.append(self.matches[match_index])
        return checked_matches

    @staticmethod
    def _format_number(value: float) -> str:
        return f"{value:g}"

    @staticmethod
    def _rule_from_values(
        keyword: object,
        x: object,
        y: object,
        width: object,
        height: object,
        rotation: object,
        note: object,
    ) -> LayoutRule:
        normalized_keyword = str(keyword).strip()
        if not normalized_keyword:
            raise ValueError("规则关键词不能为空")
        try:
            x_value = float(x)
            y_value = float(y)
            width_value = float(width)
            height_value = float(height)
            rotation_value = float(rotation)
        except ValueError as exc:
            raise ValueError(f"规则 {normalized_keyword} 的坐标必须是数字") from exc
        if width_value <= 0 or height_value <= 0:
            raise ValueError(f"规则 {normalized_keyword} 的宽高必须大于0")
        return LayoutRule(
            keyword=normalized_keyword,
            x=x_value,
            y=y_value,
            width=width_value,
            height=height_value,
            rotation=rotation_value,
            note=str(note),
        )

    @staticmethod
    def _rule_signature(rules: list[LayoutRule]) -> RuleSignature:
        return tuple(
            (
                rule.keyword,
                rule.x,
                rule.y,
                rule.width,
                rule.height,
                rule.rotation,
                rule.note,
            )
            for rule in rules
        )
