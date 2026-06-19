# CURRENT_TASKS — EZCAD Auto Layout 交接

> 给接手的新对话:本文件是当前进度的权威交接。先读这里,再按需看代码。

## 这是什么

扫码枪扫订单号 → 在素材目录搜对应文件 → 按规则匹配坐标 → 导入雕刻软件(EZCAD 等)。
Python 3 + Tkinter 桌面程序。入口 `main.py`,核心在 `ezcad_auto_layout/`。

## 并入「订单自动化与排版系统」增量方案(2026-06-19,新对话先读)

本工具现在是更大方案的「扫码生产/雕刻」一环。**权威设计 = `C:\Users\Administrator\.claude\plans\ezcad2-7-6-flower-c-users-administrator-staged-wren.md`**(跨 flower / flower/automation / Ezcad 三仓;基线 A=增量扩展,不重写现有扫码导入)。

**Ezcad 本仓待做**(计划 Phase 4 + 退款拦截):
- **扫码生产页**:素材先由 flower 生成 → flower/inbox-service 批量导出**订单号条形码**(含每单文件数 N) → 扫订单号 → 现有 `search.py` 找该单全部 `-1/-2` 素材 → 导入 EZCAD(现有 `ezcad_automation.py`)。
- **退款拦截钩子**:扫码准备雕刻/印刷**前**,调 inbox-service `POST /inbox/orders/{id}/recheck` 拿店小秘实时状态(店小秘 API 不开放、靠扩展重抓);已退款/取消 → **强警告并阻断导入**(计划 D4:雕刻前=阻断;查询失败也阻断)。落点 = `ezcad_auto_layout/app.py` 导入前钩子。
- **多文件/其他商品提醒**:扫码后显示「本单 N 个生产文件」「此订单还有其他商品请配货」(数据来自 inbox 订单的 `items[]` 中 is_target_box=false 项)。
- **新增 inbox-service 客户端模块**:HTTP 调 `http://127.0.0.1:8770`(flower/automation/inbox-service)。

**现状边界(别误以为已做)**:当前完全离线,扫订单号 → 本地文件名搜索 → 导入 EZCAD,**无任何店小秘/退款/订单状态对接**;`-1/-2` 多文件仅基础支持,无"其他商品"提醒。
**纪律**:跨仓契约 `flower/automation/contracts/order.schema.json` **只走计划/协调线程改**。

## 当前状态

- **活跃分支:`claude/p0-p1`**(主目录已检出),跟踪 `origin/main`。`master` 是旧的,别用。
- **远程仓库:https://github.com/M13-Perfect/Ezcad2.7.6**(`origin`)。代码在 `main` 分支(= 本地 claude/p0-p1)。推送:`git push origin claude/p0-p1:main`。凭据走 GitHub Desktop 缓存(`gh` 未登录)。
- 全部历史在 `git log --oneline`。截至 2026-06-13,**87 个测试全绿**。

## Python(已统一,2026-06-14 起)

放弃 Win7(用户确认"可只要 Win10+")后,**统一用标准 Python 3.12** 跑应用 / 跑测试 / 打包:`%LocalAppData%\Programs\Python\Python312\python.exe`(`py -3.12`)。已装 `pillow + pyinstaller + customtkinter`。
- ~~msys64 py3.14~~:不再用(没 pip,装不了 customtkinter)。
- ~~py3.8 / build-win7.ps1~~:**已废弃**——新界面用 CustomTkinter,Win7/py3.8 路线不再维护(旧的 ttk 版 Win7 zip 仍在 release/ 里给那台老机,但不会再更新)。

跑测试(从项目根目录):
```powershell
$env:PYTHONPATH = "C:\Users\Administrator\Documents\Ezcad2.7.6"
py -3.12 -m unittest discover -s tests
```
> 测试时 stderr 会刷一堆 `invalid command name ..._windows_set_titlebar_icon` —— 那是 CustomTkinter 的 `after()` 回调在测试销毁 root 后才触发的无害噪音,只要最后是 `OK` 就行。

## 已完成的功能(按时间)

1. P0/P1 界面:搜索按钮移位、扫码后全选订单号、规则双击编辑、规则改动自动重算、预览面板(Pillow,矢量找同名 PNG)、复选框导入、文件名/目录分列+重名高亮。
2. 检测运行中的 EZCAD **按进程 exe 名**匹配(不再靠窗口标题,避免把"Ezcad2.7.6"文件夹窗口误判);"确认导入"按钮改名"导入"。
3. 订单号归一化:去掉 `数量~` 前缀和 `-序号` 后缀(`1~4042176032-1` → `4042176032`),避免漏搜背面。
4. 未匹配规则告警:搜索后某条规则(如 back)没匹配到素材时状态栏红字提示。
5. 默认**只勾第一行**(不再全勾);类型列显示**文件扩展名**(dxf/png/svg)而非 vector/bitmap。
6. **检测不到雕刻软件 → 弹窗提示"请手动打开"**,不再自动启动新实例。
7. 导入成功后**留在雕刻软件、不弹窗、不抢焦点**,本应用只在状态栏静默记一笔。
8. **多软件命名预设**:`config.EngravingProfile`(名称 / exe 路径 / 矢量·位图导入快捷键);主界面"雕刻程序"下拉切换,"设置"弹窗增删改;快捷键可配(`ctrl+b`、`ctrl+shift+i`、`f3`)。旧的单 `ezcad_exe` 配置会自动迁移成一个 EZCAD 预设。
9. **打包**:见下。

> 注:曾做过"同设计多格式(dxf/png/svg)折叠成一行 + 格式切换",用户觉得 ROI 低,已**回退**为一文件一行。

14. **导入后自动居中(2026-06-14,已真机验证)**:用户要"导入后自动 Ctrl+T→X/Y=0→应用"把对象放到原点(居中),因为 EZCAD 的"放到原点"没快捷键。
    - 走"先探测再写"路线。`tools/inspect_transform_dialog.py` 探测出「变换」对话框控件(EzCad2.7.6 定制版):X 输入框 id **1066**、Y id **1081**、应用(A) 按钮 id **1105**、相对位置复选框 id **1448**、对话框级"移动"标签 radio id **1128**;「变换」菜单命令 id **32818**;文件→导入矢量文件 = **Ctrl+B = 菜单 id 32807**、导入位图 = Ctrl+W = 32781。对话框分页,只有当前标签页控件可见 → 按"控件ID + 可见"定位(版本相关,换 EZCAD 需重新探测)。
    - 实现:`ezcad_automation.EzcadAutomation.center_selected_at_origin()` 用窗口消息驱动「变换」框:找/开对话框→点"移动"标签→确保"相对位置"关→X/Y 填 0(WM_SETTEXT)→点应用(BM_CLICK)→**关掉对话框(WM_CLOSE)防残留**。尽力而为,定位不到就静默跳过,不拖垮导入。`import_files(actions, auto_center=...)` 在每个文件导入后调用它。
    - 开关:`config.Settings.auto_center`(默认 **关**),设置对话框里"导入后自动放到原点(居中)"复选框,持久化。
    - **已在本机 EZCAD 真机端到端验证**:导入用户的 `6939729901388.dxf` → 对象精确居中到 (0,0)(选框 X/Y≈-100~+100,尺寸 201×200.7),「变换」框自动关闭。
    - 注意:**多文件 + 自动居中会各自居中到原点→叠在一起**(适合一次导一个)。EZCAD 安装在本机 `Desktop\2.7.6定制版\EzCad2.exe`,可用 py3.12 脚本自测(临时脚本用完即删)。
    - 测试:`test_automation` 加了 auto_center 调用顺序断言;`test_config` 加 auto_center 往返;两处 smoke 的 import_files 断言补 `auto_center=False`。

13. **CustomTkinter 深色界面重写(2026-06-14)**:用户很喜欢之前展示的深色 mockup,要求前端做成那个样子;并确认**可只支持 Win10+**(放弃 Win7)。
    - 框架从 ttk 换成 **CustomTkinter**(`pip install customtkinter`,深色圆角)。`app.py` 整层重写:深色圆角卡片、蓝色「导入」、图钉置顶按钮、齿轮设置、🔍搜索、绿色"已找到 N 个素材"、`CTkScrollableFrame` 行列表(复选框 + 文件名 + 类型胶囊,不支持类型显红"不支持"胶囊+禁用)、重名行高亮、点击行→可折叠小预览。`main.py` 用 `ctk.CTk()`。
    - **结果不再是 Treeview**:状态存 `self.rows`(每行 {index,var,frame,importable,duplicate})+ `self.checked`(已勾选 index 集合);`self.selected_index` 给预览。默认只勾**第一个可导入**行。
    - 设置对话框用 `CTkToplevel`:素材目录 / 雕刻程序(`CTkOptionMenu` 选当前 + 新增/编辑/删除)/ 关键词规则(列表 + 新增/编辑/删除)。`grab_set` 用 `after(50,...)` 延迟(CTkToplevel 刚建时 grab 会报错)。
    - 打包:`build.ps1` 加 `customtkinter` 依赖 + `--collect-all customtkinter`。**产物 `release\EzcadAutoLayout-v0.1.0.zip`(Win10+)已验证:解压 exe 能启动、置顶生效、界面=mockup。** 也生成了 Inno 安装包(用户之前说压缩包就够,安装包可不发)。
    - 入口/启动:`run_app.bat` 改用 py3.12 的 pythonw。
    - 测试改 `py3.12` 跑、改用 CTk 行模型(`app.rows`/`app.checked`,不再有 `results_tree`);`_profile_from_form` 现在多收一个 `profiles` 参数。**全量 85 测试绿**。

12. **紧凑置顶窗口 + 移除坐标 UI(2026-06-13)**:界面改成"边做 CAD 边扫码导入"的小工具(约 360×290)。改动在 `app.py` + `config.py`:
    - **去掉坐标摆放区**:删结果列表的 X/Y/宽/高/旋转 列、底部整块规则表、"保存规则"。数据层 `LayoutRule` 坐标字段保留(兼容旧配置),但 UI 不再出现坐标;新建规则坐标存 0。
    - **保留关键词匹配**(用户选定"只删坐标、留关键词"):front/back/序号 匹配照旧,决定"规则"列和"漏件"提示。
    - **统一「设置」对话框**(`open_settings`):素材目录、雕刻程序(当前程序下拉 + "管理…"→`open_software_settings` 增删改)、关键词规则(关键字+备注两列)。主窗只剩 订单号+搜索+结果+导入。
    - **图钉置顶**:顶栏"置顶"勾选框切 `wm_attributes("-topmost")`,状态存 config(`always_on_top`,默认开);窗口被激活(从 EZCAD 点回来)自动聚焦+全选订单号框 → 点一下窗口即可扫码。
    - 规则改为 `self.rules` 列表(不再是 Treeview);删了 `_rules_from_table`/`_load_rules_to_table`/`save_rules`/`add_rule_dialog`/`edit_selected_rule`/`delete_selected_rule`/`_open_rule_dialog`/`_rule_from_values`/`_current_settings`/`_place_preview_sash`。
    - 状态列显示中文:已匹配 / 可导入 / 不支持(模型层仍是 ready/missing rule/unsupported,仅显示层映射 `_STATUS_DISPLAY`)。
    - 预览改为底部"▸预览"可折叠小缩略图,默认收起。
    - 测试同步改(列常量 `STATUS_COLUMN=3`、规则用 `self.rules`、删坐标校验测试、新增 always_on_top 测试);**全量 89 测试绿**。

11. **规则匹配不再拦截导入(2026-06-13)**:发现**规则里的坐标(x/y/宽/高/旋转)根本没用在导入上**——`import_files`/`build_import_actions` 从不读坐标,只用文件类型选矢量/位图快捷键;坐标仅在表格/确认框里显示。所以"规则未匹配"原来唯一的实际后果就是**把文件拦着导不进去**(像 `订单号.dxf` 这种不含 front/back 关键词、也无 `-1/-2` 序号的文件)。
    - 改法(方案 A,用户选定):把"能否导入"和"有没有规则"拆开。新增 `LayoutMatch.is_importable`(=文件类型受支持即可),`is_blocked` 重定义为"不可导入"=仅"不支持的类型"。`build_import_actions` 改为只跳过 `not is_importable`;app 的"无法导入"告警只在勾选了**不支持类型**时弹。确认框现在也会列出无规则的文件(标"按默认位置导入")。规则降级为可选信息,随时可回退。
    - **注意**:搜索后那条红字 `⚠ 规则【front、back】未匹配到素材,请确认是否漏件` 是**另一个方向**的提示(规则→没找到对应文件),仍会显示但**不阻止导入**。如果用户的实际工作流就是"纯订单号文件、不分正反面",建议在「设置」里**删掉 front/back 这两条示例规则**,红字就不再出现、导入照常。
    - 单测覆盖:`test_rules`/`test_models`/`test_automation` 已更新,新增 `test_bare_order_number_file_is_importable_without_a_matching_rule` 锁定本次场景。

10. **无感导入(2026-06-13)**:解决导入时"EZCAD 窗口被缩小 + 闪出文件选择框"两个干扰。改动都在 `ezcad_automation.py`:
    - **不缩小窗口**:原 `focus_ezcad_window` 无条件 `SW_RESTORE`,会把**最大化**的 EZCAD 还原成更小的尺寸。改为**仅当窗口最小化(`IsIconic`)时才 `SW_RESTORE`**,最大化/正常窗口保持原样。
    - **隐藏文件框**:EZCAD 用快捷键导入必然弹"打开文件"对话框(粘贴路径就靠它)。无法跳过,改为**对话框一出现就移到屏幕外**(`_suppress_open_dialog`:发完快捷键后 diff 顶层窗口,找到 EZCAD 进程新开的窗口 → `SetWindowPos` 到 -32000;仍用原来的剪贴板粘贴+回车确认;检测不到则回退到原来的等待)。
    - 没用 `WM_DROPFILES` 拖放导入:跨进程 HDROP 在 Win7+ 不可靠,且不确定 EZCAD 是否接受拖放。
    - 单测已覆盖(最大化不还原/最小化才还原/对话框移屏外)。**待真机(开着 EZCAD)验证视觉效果**;慢机器上对话框可能仍有极短一闪,届时再决定是否升级为"消息驱动+隐藏"(需要 EZCAD 对话框控件 ID,得真机调)。

## 打包(已做好)

一键构建(标准 Python 3.12):
```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```
产物在 `release\`:
- `EzcadAutoLayout-Setup-v0.1.0.exe`(~12MB)—— **安装包**(Inno Setup)。用户级、无 UAC、装到 `%LocalAppData%\Programs\EzcadAutoLayout`,开始菜单+桌面快捷键+卸载。脚本是 `installer.iss`。
- `EzcadAutoLayout-v0.1.0.zip`(~14MB)—— 绿色免安装版。

要点:
- 打包体积约 31MB(已排除 Pillow 的 AVIF 编解码器省 7.5MB;**不用 UPX**——会被火绒误报)。
- 冻结(打包)时配置 `settings.json` 存在 exe 旁的 `config\`;若装在只读目录(如 Program Files)自动退回 `%APPDATA%\EzcadAutoLayout\`(逻辑在 `config.py` 的 `_default_config_path`)。
- Inno Setup 是 scoop 装的:`iscc` 在 `C:\Users\Administrator\scoop\shims\iscc.exe`。
- `dist/ build/ release/` 已 gitignore,不进库。
- 详见 `PACKAGING.md`。

## Windows 7 专用版(2026-06-13 已做)

**根因**:正常包用 Python 3.12 打的,**Python 3.9+ 依赖 `api-ms-win-core-path-l1-1-0.dll`(Win8 才有的 PathCch API 集),Win7 没有**。所以在 Win7 上:解压直接跑 → "缺 api-ms-win-core-path-l1-1-0.dll" / "Failed to load python312.dll";用安装包 → Inno 的 UNC 报错(次要问题)。**杀软/VC 运行库都不是原因。**

**解法**:用 **Python 3.8(最后一个支持 Win7 的版本)** 单独打一个 Win7 包。
- 打包机已装 **Python 3.8.10 64 位**(`py -3.8`,装在 `%LocalAppData%\Programs\Python\Python38`,未动 3.9/3.10/3.12)。
- 3.8 环境里:`pillow==10.4.0`(<11,最后带 3.8 wheel 的)、`pyinstaller==5.13.2`(Win7 安全的 bootloader;6.x 对 Win7 有不确定性)。
- 构建脚本:**`build-win7.ps1`**(独立于 `build.ps1`,不影响正常 3.12 包)。产物:`release\EzcadAutoLayout-v0.1.0-win7.zip`(~11.5MB,解压后 ~25.6MB)。绿色版,解压双击即用,**绕开安装包的 UNC 问题**。
- 已用 `pefile` 验证:exe 和 python38.dll **均不导入** `api-ms-win-core-path*`;UCRT 已本地打包(`ucrtbase.dll`、`vcruntime140.dll`、13 个 `api-ms-win-crt-*.dll`)。**待真机(Win7 SP1)实测确认能启动+功能正常。**

## 待办 / 进行中

- **【DXF 尺寸·搁置】**用户反馈 DXF 导入后尺寸要手动调,根治应在 **flower 生成端**(按真实毫米输出坐标 + `$INSUNITS=4`)。但用户说"导出格式先别动(涉及美工,不好拍板)"→ **暂不改 flower**,等用户点头再说。
- **【自动居中·已完成待用户真机确认】**"导入后自动放到原点"已实现 + 本机真机验证通过(见已完成 #14)。默认关,设置里开。待用户在自己流程上确认手感(尤其多文件场景是否需要"不叠加")。
- **【当前交付,2026-06-14】新界面成品 = `release\EzcadAutoLayout-v0.1.0.zip`(Win10+,CustomTkinter 深色)。** 已在本机验证 exe 能启动 + 默认置顶。待目标机确认:界面=mockup、置顶压住 EZCAD、点窗口能直接扫码、设置里改素材目录/程序/规则、导入正常。
- 下面的 **Win7 相关待办在放弃 Win7(改 Win10+)后已失效**,仅留档备查:
- ~~**Win7 包待真机验证**~~:把 `release\EzcadAutoLayout-v0.1.0-win7.zip` 拷到那台 Win7 SP1,解压后双击 `EzcadAutoLayout.exe`,确认能开界面 + 搜素材 + 导入。若仍报错,把确切弹窗发回。
- **无感导入待真机验证**:开着 EZCAD(建议最大化)点导入,确认①EZCAD 窗口不再被缩小、②看不到(或仅极短一闪)文件选择框、③素材正常导入。该 zip 已含此改动。
- **紧凑置顶窗口待真机验证**:确认①窗口小且可"置顶"压在 EZCAD 上、②从 EZCAD 点回小窗能直接扫码(订单号框自动聚焦全选)、③「设置」里能改素材目录/雕刻程序/关键词规则、④预览可折叠。该 zip 已含此改动。
- **安装包的 UNC 报错(图1)** 暂未单独修;Win7 用绿色 zip 即可绕开。若客户坚持要安装包,再查 Inno 在该机上解析 `{autopf}`/`{localappdata}\Programs` 的问题。
- 可选:Win7 版若要做安装包,同样要用 3.8 的 `dist\win7\EzcadAutoLayout` 作为内容重新 `iscc`。
- 可选:安装向导加简体中文语言文件(当前向导是英文,应用界面是中文)。
- 可选:不同雕刻软件支持的格式不同(EZCAD 不吃 SVG、LightBurn 吃),将来可把"支持格式"也并入 EngravingProfile。

## 验证技巧

- GUI 无法用 computer-use 抓 msys pythonw 窗口;用脚本驱动 `AutoLayoutApp` + `PIL.ImageGrab` 抓图(临时脚本用完即删)。
- 真机验证 EZCAD 检测/导入会真实发按键,需 EZCAD 开着。
