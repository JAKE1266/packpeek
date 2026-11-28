# 更新日志

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式,
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [1.0.1] - 2026-11-27

### 修复
- 损坏 ZIP 配合 `--overwrite` 不再截断已有文件;整个归档先写入暂存区,
  完整读取成功后才原子替换目标
- `--strict` 遇到不安全条目时不再提前写入任何正常条目
- Windows 旧编码终端下的中文帮助、列表与错误输出统一为 UTF-8

### 发布
- cjktable 移入私有 `packpeek._vendor` 命名空间,移除 Git 运行时依赖与顶级包冲突
- CI 改为构建真实 wheel/sdist,并在仓库外安装后运行 32 项测试与冒烟
- sdist 显式包含更新日志和测试文件

## [1.0.0] - 2026-11-21

### 新增
- 格式探测:按后缀优先、魔数兜底(PK/gzip/BZip2/XZ/ustar)
- `list` 条目列表(名称/大小/是否目录/修改时间;ZIP 额外含压缩后大小)
- `test` 完整性校验:ZIP 逐条 CRC;TAR 逐成员全量读取
- `extract` 安全解压:
  - 防 Zip-Slip:`..` 越界、绝对路径、Windows 盘符一律拒绝
  - 拒绝符号/硬链接与设备等特殊条目(链接目标可能指向包外)
  - `--overwrite` 默认关闭(已存在文件跳过,不静默覆盖)
  - `--strict` 遇不安全条目直接中止;默认拒绝该条目并继续
- `--json` 全部子命令支持;列表为 cjktable 对齐表格
- 25 个单元测试(含恶意路径条目的拦截用例);
  GitHub Actions 三系统 × 三 Python 版本 CI(打包→列表→校验→解包冒烟)
