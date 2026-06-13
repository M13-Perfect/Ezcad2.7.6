# 打包与交付说明

把本应用做成"客户机器上双击即用、无需装 Python"的程序。

## 交付方式怎么选

| 方式 | 是什么 | 适合 | 缺点 |
|------|--------|------|------|
| **安装包(已做)** | 双击安装、开始菜单/桌面快捷键、可卸载 | 给客户的正式交付 | —— |
| 绿色版(已做) | 一个文件夹打成 zip,解压即用 | 免安装/U 盘携带 | 是个文件夹,得整体保留 |
| 单文件 exe | 一个 .exe | 自己临时用、单台机器 | 火绒等杀软易误报;启动慢;配置易丢 |

**为什么不用单文件 exe**:它每次启动要把自己解压到临时目录 → 启动慢、且"自解压"行为常被火绒等国产杀软误判;配置文件 `settings.json` 也会落到不确定位置。

## 一键构建

需要**标准 Windows Python 3.12**(不是 msys2 的 python)。在项目根目录运行:

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

会依次产出(都在 `release\`):

- `EzcadAutoLayout-Setup-v0.1.0.exe`(约 12 MB)—— **安装包**,给客户的首选。
- `EzcadAutoLayout-v0.1.0.zip`(约 14 MB)—— 绿色版,解压双击 `EzcadAutoLayout.exe` 即用。

打包体积约 31 MB(内含整个 Python 运行时,客户机器无需装 Python;与 EZCAD 本体 42.5 MB 同量级)。已排除用不到的 AVIF 编解码器省了 7.5 MB;**不用 UPX 压缩**——它虽能再压一半,但 UPX 包正是火绒最易误报的。

## 安装包行为

- **用户级安装,不需要管理员/UAC**:装到 `%LocalAppData%\Programs\EzcadAutoLayout`。
- 自动建开始菜单快捷键、可选桌面快捷键、"添加或删除程序"里有卸载项。
- 该目录可写,所以配置 `settings.json` 就存在程序目录的 `config\` 下。
- 卸载会清掉程序和配置,不留垃圾(已验证装→卸全流程)。

> 如需装到 `Program Files`(系统级、需管理员),应用会自动把配置改存到 `%APPDATA%\EzcadAutoLayout\`(因为 Program Files 普通用户不可写)。

## 客户首次运行要配置的项

打包时的默认值是本机路径,客户需在界面上改成自己的:

1. **雕刻程序**:点「设置」→ 新增/编辑,填好雕刻软件的 exe 路径和导入快捷键(矢量/位图)。
2. **素材目录**:点「选择」指向客户的素材根目录。
3. 配置会保存在 `EzcadAutoLayout.exe` 同级的 `config\settings.json`,随文件夹一起备份/迁移。

> 注意:雕刻软件本身不在打包内。客户机器上要另装好雕刻软件;本应用只负责搜素材、按规则导入。

## 升级为正规安装包(可选)

若要"双击安装 + 桌面快捷键 + 卸载",在绿色版基础上用 [Inno Setup](https://jrsoftware.org/isdl.php) 包一层即可(把 `dist\EzcadAutoLayout\` 作为安装内容,目标目录选可写位置或让配置写入 `%APPDATA%`)。本机当前未安装 Inno Setup。
