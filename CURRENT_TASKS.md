# CURRENT_TASKS — EZCAD Auto Layout 交接

> 给接手的新对话:本文件是当前进度的权威交接。先读这里,再按需看代码。

## 这是什么

扫码枪扫订单号 → 在素材目录搜对应文件 → 按规则匹配坐标 → 导入雕刻软件(EZCAD 等)。
Python 3 + Tkinter 桌面程序。入口 `main.py`,核心在 `ezcad_auto_layout/`。

## 当前状态

- **活跃分支:`claude/p0-p1`**(主目录已检出),跟踪 `origin/main`。`master` 是旧的,别用。
- **远程仓库:https://github.com/M13-Perfect/Ezcad2.7.6**(`origin`)。代码在 `main` 分支(= 本地 claude/p0-p1)。推送:`git push origin claude/p0-p1:main`。凭据走 GitHub Desktop 缓存(`gh` 未登录)。
- 全部历史在 `git log --oneline`。截至 2026-06-13,**87 个测试全绿**。

## 两个 Python(关键,别混)

| 用途 | 解释器 | 备注 |
|------|--------|------|
| 跑应用 / 跑测试 | **msys64 Python 3.14** `C:\msys64\ucrt64\bin\python.exe` | run_app.bat 写死;有 Pillow,无 pytest |
| 打包 | **标准 Python 3.12** `py -3.12` | 已装 pillow + pyinstaller |

跑测试:
```powershell
$env:PYTHONPATH = "C:\Users\Administrator\Documents\Ezcad2.7.6"
C:\msys64\ucrt64\bin\python.exe -m unittest discover -s tests -q
```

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

## 待办 / 进行中

- **【打包安装问题(2026-06-13)】用户反馈"安装时遇到几个问题",具体报错未提供。接手第一步:让用户描述安装时的确切现象/报错截图,再定位。**
  可能方向(待证实):杀软(火绒)拦截、快捷键/路径、安装向导英文(应用本身中文)、某些机器缺 VC 运行库等。
- 可选:安装向导加简体中文语言文件(当前向导是英文,应用界面是中文)。
- 可选:不同雕刻软件支持的格式不同(EZCAD 不吃 SVG、LightBurn 吃),将来可把"支持格式"也并入 EngravingProfile。

## 验证技巧

- GUI 无法用 computer-use 抓 msys pythonw 窗口;用脚本驱动 `AutoLayoutApp` + `PIL.ImageGrab` 抓图(临时脚本用完即删)。
- 真机验证 EZCAD 检测/导入会真实发按键,需 EZCAD 开着。
