from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .config import DEFAULT_CONFIG_PATH, Settings, load_settings, save_settings
from .ezcad_automation import EzcadAutomation, build_import_actions
from .models import LayoutMatch, LayoutRule
from .rules import apply_layout_rules, has_blocked_matches
from .search import find_materials


_STALE_RESULTS_TITLE = "\u641c\u7d22\u7ed3\u679c\u5df2\u8fc7\u671f"
_STALE_RESULTS_MESSAGE = "\u8bf7\u91cd\u65b0\u641c\u7d22\u7d20\u6750"
_CONTROL_KEY_MASK = 0x0004
RuleSignature = tuple[tuple[str, float, float, float, float, float, str], ...]


class AutoLayoutApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("EZCAD Auto Layout")
        self.settings = load_settings(DEFAULT_CONFIG_PATH)
        self.matches: list[LayoutMatch] = []
        self.last_search_order = ""
        self.last_material_root = ""
        self.last_rule_signature: RuleSignature = ()
        self.result_drag_start_item = ""
        self.result_drag_base_selection: tuple[str, ...] = ()

        self.order_var = tk.StringVar(master=root)
        self.material_root_var = tk.StringVar(master=root, value=self.settings.material_root)
        self.ezcad_exe_var = tk.StringVar(master=root, value=self.settings.ezcad_exe)

        self._build_ui()
        self._load_rules_to_table()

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

        ttk.Label(form, text="素材目录").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(form, textvariable=self.material_root_var).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Button(form, text="选择", command=self.choose_material_root).grid(
            row=1,
            column=2,
            sticky="ew",
            padx=(6, 0),
            pady=2,
        )

        ttk.Label(form, text="EZCAD").grid(row=2, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(form, textvariable=self.ezcad_exe_var).grid(row=2, column=1, sticky="ew", pady=2)
        ttk.Button(form, text="选择", command=self.choose_ezcad_exe).grid(
            row=2,
            column=2,
            sticky="ew",
            padx=(6, 0),
            pady=2,
        )

        actions = ttk.Frame(container)
        actions.grid(row=1, column=0, sticky="ew", pady=(8, 8))
        ttk.Button(actions, text="搜索素材", command=self.search_materials).pack(side="left")
        ttk.Button(actions, text="保存规则", command=self.save_rules).pack(side="left", padx=(6, 0))
        ttk.Button(actions, text="确认导入", command=self.confirm_and_import).pack(side="left", padx=(6, 0))

        panes = ttk.PanedWindow(container, orient=tk.VERTICAL)
        panes.grid(row=2, column=0, sticky="nsew")

        results_frame = ttk.Frame(panes)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)
        self.results_tree = ttk.Treeview(
            results_frame,
            columns=("type", "rule", "x", "y", "width", "height", "rotation", "status", "path"),
            show="headings",
            selectmode="extended",
            height=12,
        )
        self._configure_tree(
            self.results_tree,
            {
                "type": ("类型", 80),
                "rule": ("规则", 110),
                "x": ("X", 70),
                "y": ("Y", 70),
                "width": ("宽", 70),
                "height": ("高", 70),
                "rotation": ("旋转", 70),
                "status": ("状态", 100),
                "path": ("路径", 420),
            },
        )
        self.results_tree.grid(row=0, column=0, sticky="nsew")
        self.results_tree.bind("<ButtonPress-1>", self._start_results_drag_selection)
        self.results_tree.bind("<B1-Motion>", self._extend_results_drag_selection)
        results_scroll = ttk.Scrollbar(results_frame, orient=tk.VERTICAL, command=self.results_tree.yview)
        results_scroll.grid(row=0, column=1, sticky="ns")
        self.results_tree.configure(yscrollcommand=results_scroll.set)
        panes.add(results_frame, weight=2)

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
        rules_scroll = ttk.Scrollbar(rules_panel, orient=tk.VERTICAL, command=self.rules_tree.yview)
        rules_scroll.grid(row=0, column=1, sticky="ns")
        self.rules_tree.configure(yscrollcommand=rules_scroll.set)

        rule_actions = ttk.Frame(rules_panel)
        rule_actions.grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Button(rule_actions, text="新增规则", command=self.add_rule_dialog).pack(side="left")
        ttk.Button(rule_actions, text="删除规则", command=self.delete_selected_rule).pack(side="left", padx=(6, 0))
        panes.add(rules_panel, weight=1)

    @staticmethod
    def _configure_tree(tree: ttk.Treeview, columns: dict[str, tuple[str, int]]) -> None:
        for column, (heading, width) in columns.items():
            tree.heading(column, text=heading)
            tree.column(column, width=width, minwidth=50, stretch=column in {"path", "note"})

    def _search_from_order_entry(self, _event: tk.Event | None) -> str:
        self.search_materials()
        return "break"

    def choose_material_root(self) -> None:
        current = self.material_root_var.get().strip()
        initial_dir = current if current and Path(current).exists() else str(Path.home())
        selected = filedialog.askdirectory(initialdir=initial_dir)
        if selected:
            self.material_root_var.set(selected)

    def choose_ezcad_exe(self) -> None:
        current = self.ezcad_exe_var.get().strip()
        initial_dir = str(Path(current).parent) if current else str(Path.home())
        selected = filedialog.askopenfilename(
            initialdir=initial_dir,
            filetypes=(("EZCAD executable", "EzCad2.exe"), ("Executable", "*.exe"), ("All files", "*.*")),
        )
        if selected:
            self.ezcad_exe_var.set(selected)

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
        self.matches = apply_layout_rules(materials, rules)
        self.last_search_order = order_number
        self.last_material_root = material_root
        self.last_rule_signature = self._rule_signature(rules)
        self._refresh_results()
        if not self.matches:
            messagebox.showinfo("未找到素材", "没有找到匹配素材")

    def _refresh_results(self) -> None:
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        for index, match in enumerate(self.matches):
            rule = match.rule
            values = (
                match.material.file_type.value,
                rule.keyword if rule else "",
                self._format_number(rule.x) if rule else "",
                self._format_number(rule.y) if rule else "",
                self._format_number(rule.width) if rule else "",
                self._format_number(rule.height) if rule else "",
                self._format_number(rule.rotation) if rule else "",
                match.status,
                match.material.path,
            )
            self.results_tree.insert("", tk.END, iid=f"match-{index}", values=values)

    def _start_results_drag_selection(self, event: tk.Event) -> None:
        item = self.results_tree.identify_row(event.y)
        self.result_drag_start_item = item
        self.result_drag_base_selection = tuple(self.results_tree.selection())

    def _extend_results_drag_selection(self, event: tk.Event) -> str | None:
        if not self.result_drag_start_item:
            return None
        current_item = self.results_tree.identify_row(event.y)
        if not current_item:
            return None

        children = list(self.results_tree.get_children())
        try:
            start_index = children.index(self.result_drag_start_item)
            current_index = children.index(current_item)
        except ValueError:
            return None

        lower, upper = sorted((start_index, current_index))
        dragged_items = tuple(children[lower : upper + 1])
        if int(getattr(event, "state", 0)) & _CONTROL_KEY_MASK:
            selection = tuple(dict.fromkeys((*self.result_drag_base_selection, *dragged_items)))
        else:
            selection = dragged_items
        self.results_tree.selection_set(selection)
        return "break"

    def add_rule_dialog(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("新增规则")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.columnconfigure(1, weight=1)

        fields = {
            "keyword": ("关键字", ""),
            "x": ("X", "0"),
            "y": ("Y", "0"),
            "width": ("宽", "10"),
            "height": ("高", "10"),
            "rotation": ("旋转", "0"),
            "note": ("备注", ""),
        }
        variables: dict[str, tk.StringVar] = {}
        for row, (key, (label, default)) in enumerate(fields.items()):
            ttk.Label(dialog, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=3)
            variable = tk.StringVar(master=dialog, value=default)
            variables[key] = variable
            ttk.Entry(dialog, textvariable=variable).grid(row=row, column=1, sticky="ew", padx=8, pady=3)

        buttons = ttk.Frame(dialog)
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", padx=8, pady=(8, 8))

        def add_rule() -> None:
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
            dialog.destroy()

        ttk.Button(buttons, text="确定", command=add_rule).pack(side="left")
        ttk.Button(buttons, text="取消", command=dialog.destroy).pack(side="left", padx=(6, 0))

    def delete_selected_rule(self) -> None:
        selected = self.rules_tree.selection()
        if not selected:
            messagebox.showwarning("未选择规则", "请选择要删除的规则")
            return
        for item in selected:
            self.rules_tree.delete(item)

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

        selected_matches = self._selected_result_matches()
        if not selected_matches:
            messagebox.showwarning("未选择素材", "请选择要导入的素材")
            return

        if has_blocked_matches(selected_matches):
            messagebox.showwarning("无法导入", "存在未匹配规则或不支持的素材")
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
                ezcad_exe=self.ezcad_exe_var.get().strip(),
                material_root=material_root,
                rules=current_rules,
            )
            save_settings(DEFAULT_CONFIG_PATH, settings)
            self.settings = settings
            actions = build_import_actions(selected_matches)
            automation = EzcadAutomation(settings.ezcad_exe)
            automation.ensure_started()
            automation.import_files(actions)
        except Exception as exc:  # Keep operator-visible failures at the GUI boundary.
            messagebox.showerror("导入失败", str(exc))
            return
        messagebox.showinfo("导入完成", "素材已导入 EZCAD")

    def _current_settings(self) -> Settings:
        return Settings(
            ezcad_exe=self.ezcad_exe_var.get().strip(),
            material_root=self.material_root_var.get().strip(),
            rules=self._rules_from_table(),
        )

    def _selected_result_matches(self) -> list[LayoutMatch]:
        selected_items = sorted(self.results_tree.selection(), key=self.results_tree.index)
        selected_matches: list[LayoutMatch] = []
        for item in selected_items:
            try:
                match_index = int(str(item).removeprefix("match-"))
            except ValueError:
                continue
            if 0 <= match_index < len(self.matches):
                selected_matches.append(self.matches[match_index])
        return selected_matches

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
