# packpeek

> 零依赖的压缩包检查与**安全解压**:zip / tar / tar.gz / tar.bz2 / tar.xz。
> 先看看里面是什么、验一验完整性,再安全地解——**路径逃逸(Zip-Slip)条目当场拒绝**。

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Dependencies](https://img.shields.io/badge/dependencies-0-blue)
![Tests](https://img.shields.io/badge/tests-32%20passing-success)

## 🛡 安全设计(主打)

| 威胁 | 防护 |
|------|------|
| Zip-Slip(`../evil.txt` 写出包外) | 解析目标路径并校验 `relative_to(目标目录)`,越界一律拒绝 |
| 绝对路径 / Windows 盘符(`/etc/passwd`、`C:\evil`) | 同上,直接拒绝 |
| 符号/硬链接条目(链接指向包外) | 默认拒绝(链接目标可能在解包后才存在,无法静态保证) |
| 设备/特殊文件条目 | 拒绝 |
| 静默覆盖用户文件 | 默认跳过已存在文件;`--overwrite` 才覆盖 |
| 坏包 | 先完整写入暂存区校验;失败时不替换任何已有文件 |

安全策略:`--strict` 遇到任何不安全条目**中止整个解压**;
默认行为是拒绝这些条目、继续解压其余内容——两种都绝不写出包外。

## ✨ 其他特性

- 🔍 **格式探测**:后缀优先、魔数兜底(改了后缀也能认出来)
- 📋 **条目列表**:名称 / 大小 / 压缩后大小 / 修改时间(cjktable 对齐表格)
- ✅ **完整性**:ZIP 逐条 CRC;TAR 逐成员全量读取校验
- 📤 **`--json`**:三个子命令都支持结构化输出
- 🧪 **32 个测试**:覆盖恶意路径、链接条目、损坏 ZIP、截断 TAR 与旧编码 CLI,
  验证包外文件不存在且坏包不会破坏已有数据

## 📦 安装

```bash
python -m pip install "https://github.com/JAKE1266/packpeek/releases/download/v1.0.1/packpeek-1.0.1-py3-none-any.whl"
packpeek --help
```

也可从源码安装:

```bash
git clone https://github.com/JAKE1266/packpeek.git
cd packpeek
python -m pip install .
```

## 🚀 快速上手

```bash
packpeek list backup.zip                 # 列出条目
packpeek test backup.tar.gz              # 完整性校验
packpeek extract backup.zip out/         # 安全解压
packpeek extract backup.zip out/ --strict
```

### 恶意压缩包实战

```
$ packpeek list demo.zip
格式:zip · 条目 2 个
名称            大小  类型  修改时间
--------------  ----  ----  -------------------
../evil.txt     4 B   文件  2026-11-21 14:17:40
docs/README.md  33 B  文件  2026-11-21 14:17:40

$ packpeek extract demo.zip out/
[OK] 解压 1 个文件 → ...\out(跳过 0 个已存在),拒绝 1 个不安全条目
  [拒绝] ../evil.txt —— 路径逃逸(绝对路径、盘符或 .. 越界)
```

## 🧰 子命令

```
packpeek list    <压缩包> [--json]                     列出条目
packpeek test    <压缩包> [--json]                     完整性校验
packpeek extract <压缩包> <目录> [--overwrite] [--strict] [--json]
```

## ❓ 常见问题

**Q: 为什么拒绝所有链接条目?**
符号/硬链接的目标可能在解包**之后**才出现(先链到包内、再补一个敏感文件),
静态检查无法保证安全。安全优先,一律拒绝;确实需要请自行解包后处理。

**Q: 会覆盖我的文件吗?**
默认跳过已存在的目标;`--overwrite` 才覆盖。所有文件先写入目标目录内的暂存区,
整个归档读取成功后才原子替换;损坏或截断的归档不会破坏已有文件。

**Q: 支持加密 zip 吗?**
暂不支持解密;加密条目在解压时会报错(列表不受影响)。路线图已记录。

**Q: 发布到 PyPI 了吗?**
尚未发布;当前从 GitHub Release 安装经过 CI 验证的 wheel。

## 📁 项目结构

```
packpeek/
├── .github/workflows/ci.yml   # CI:构建 + 三系统 × 四版本真实 wheel 测试
├── src/packpeek/
│   ├── _vendor/cjktable/      # 私有内嵌排版依赖,不污染顶级包名
│   ├── core/
│   │   ├── inspector.py       # 格式探测 / 条目列表 / 完整性
│   │   └── safe.py            # 暂存校验后原子替换的安全解压
│   └── cli.py                 # 命令行入口
├── tests/                     # 32 个单元测试与已安装包冒烟
└── pyproject.toml
```

## 🧪 开发与测试

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

## 🗺 路线图

- [ ] 加密 zip 支持(需第三方,作为可选依赖)
- [ ] `--strip N` 去掉顶层目录
- [ ] tar 条目内容哈希清单输出

## 📄 许可证

[MIT](LICENSE) —— 可自由使用、修改与分发。

---

*同系列项目:[PyToolBox](https://github.com/JAKE1266/py-toolbox) 多功能工具箱 · [CashBook](https://github.com/JAKE1266/cashbook) 命令行记账本 · [gitdash](https://github.com/JAKE1266/gitdash) Git 终端仪表盘 · [DevBox](https://github.com/JAKE1266/devbox) 前端开发工具箱 · [csvq](https://github.com/JAKE1266/csvq) SQL 查 CSV · [cjktable](https://github.com/JAKE1266/cjktable) CJK 排版微库 · [duviz](https://github.com/JAKE1266/duviz) 磁盘占用可视化 · [httpoke](https://github.com/JAKE1266/httpoke) HTTP 调试工具 · [mdown](https://github.com/JAKE1266/mdown) Markdown→HTML · [msite](https://github.com/JAKE1266/msite) 静态文档站 · [crony](https://github.com/JAKE1266/crony) cron 表达式解析 · [pomo](https://github.com/JAKE1266/pomo) 番茄钟 · [termplot](https://github.com/JAKE1266/termplot) 终端数据图表 · [filewatch](https://github.com/JAKE1266/filewatch) 目录变更监控 · [statline](https://github.com/JAKE1266/statline) 统计摘要 · [difftool](https://github.com/JAKE1266/difftool) 文本差异 · [wordfreq](https://github.com/JAKE1266/wordfreq) 词频统计 · [hexview](https://github.com/JAKE1266/hexview) 十六进制查看器 · [quicktodo](https://github.com/JAKE1266/quicktodo) 待办清单 · [envcheck](https://github.com/JAKE1266/envcheck) .env 校验 · [ipcalc](https://github.com/JAKE1266/ipcalc) 子网计算器 · [quickjournal](https://github.com/JAKE1266/quickjournal) 速记日志 · [csv2md](https://github.com/JAKE1266/csv2md) CSV→Markdown · [namecase](https://github.com/JAKE1266/namecase) 命名风格转换 · [dirsinc](https://github.com/JAKE1266/dirsinc) 目录增量同步 · [stopwatch](https://github.com/JAKE1266/stopwatch) 正计时秒表 · [wordwrap](https://github.com/JAKE1266/wordwrap) 按显示宽度换行 · [mdtoc](https://github.com/JAKE1266/mdtoc) Markdown 目录生成 · [checksum](https://github.com/JAKE1266/checksum) 批量校验和 · [gitignore-gen](https://github.com/JAKE1266/gitignore-gen) .gitignore 模板 · [filefind](https://github.com/JAKE1266/filefind) 文件搜索 · [filedupe](https://github.com/JAKE1266/filedupe) 重复文件查找 · [passgen](https://github.com/JAKE1266/passgen) 密码/口令生成 · [logparse](https://github.com/JAKE1266/logparse) 访问日志分析 · [batchrename](https://github.com/JAKE1266/batchrename) 批量重命名 · [srttool](https://github.com/JAKE1266/srttool) SRT 字幕工具 · [unitconv](https://github.com/JAKE1266/unitconv) 单位换算 · [csvlint](https://github.com/JAKE1266/csvlint) CSV 数据校验 · [datecalc](https://github.com/JAKE1266/datecalc) 日期计算 · [jsonfmt](https://github.com/JAKE1266/jsonfmt) JSON 格式化 · [colortool](https://github.com/JAKE1266/colortool) 颜色换算与对比度 · [codec](https://github.com/JAKE1266/codec) 编解码工具 · [emoji](https://github.com/JAKE1266/emoji) emoji 处理*
