# 打包与交付说明

把本应用做成"客户机器上双击即用、无需装 Python"的程序。

## 交付方式怎么选

| 方式 | 是什么 | 适合 | 缺点 |
|------|--------|------|------|
| **绿色版(推荐)** | 一个文件夹打成 zip,解压即用 | 给客户的常规交付 | 是个文件夹,得整体保留 |
| 单文件 exe | 一个 .exe | 自己临时用、单台机器 | 火绒等杀软易误报;启动慢;配置易丢 |
| 正规安装包 | 双击安装、桌面快捷键、可卸载 | 量产、对外正式发布 | 需额外装 Inno Setup 打包 |

**为什么不推荐单文件 exe**:它每次启动要把自己解压到临时目录 → 启动慢、且"自解压"行为常被火绒等国产杀软误判;配置文件 `settings.json` 也会落到不确定的位置。绿色版即时启动、误报低、配置就在文件夹里看得见。

## 构建绿色版

需要**标准 Windows Python 3.12**(不是 msys2 的 python)。在项目根目录运行:

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

产物:`dist\EzcadAutoLayout\`(约 39 MB,含 `EzcadAutoLayout.exe` 和 `_internal` 依赖目录)。
把**整个 `EzcadAutoLayout` 文件夹**压成 zip 交给客户,解压后双击 `EzcadAutoLayout.exe` 即可。

当前已生成:`release\EzcadAutoLayout-v0.1.0.zip`(约 18 MB)。

## 客户首次运行要配置的项

打包时的默认值是本机路径,客户需在界面上改成自己的:

1. **雕刻程序**:点「设置」→ 新增/编辑,填好雕刻软件的 exe 路径和导入快捷键(矢量/位图)。
2. **素材目录**:点「选择」指向客户的素材根目录。
3. 配置会保存在 `EzcadAutoLayout.exe` 同级的 `config\settings.json`,随文件夹一起备份/迁移。

> 注意:雕刻软件本身不在打包内。客户机器上要另装好雕刻软件;本应用只负责搜素材、按规则导入。

## 升级为正规安装包(可选)

若要"双击安装 + 桌面快捷键 + 卸载",在绿色版基础上用 [Inno Setup](https://jrsoftware.org/isdl.php) 包一层即可(把 `dist\EzcadAutoLayout\` 作为安装内容,目标目录选可写位置或让配置写入 `%APPDATA%`)。本机当前未安装 Inno Setup。
