# 更新日志

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式,
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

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
