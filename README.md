# 🍱 DotfileBento

Local preview and export for a small allowlist of Zsh, Starship, Oh My Posh and PowerShell configuration. Python 3.10+; no dependencies or network.

```sh
python dotfilebento.py plan --source examples/home
python dotfilebento.py export --source examples/home --out dotfiles-export
python -m unittest -v
```

Repeat `--file` to select specific allowlisted files (`--help` lists them). `plan` never writes. `export` requires a new destination and fails closed if a selected file is blocked. Missing optional files are reported and skipped. No apply, sync, Git push or shell execution. The source should be a trusted local directory, not a shared or concurrently writable location.

本地预览并导出；不覆盖原配置，也不会运行或上传它们。不会扫描整个家目录。遇到软链接、明显密钥特征或非 UTF-8 文件会拒绝导出。密钥检测不是完整的数据防泄漏工具：导出前请人工检查配置，尤其是私有地址、个人信息和自定义变量。**导出是明文，不要把导出目录直接提交到公开仓库。** Windows 请在自己控制访问权限的目录下保存。

### 🔍 Local drift / 配置差异

```sh
python dotfilebento.py drift --source examples/home --against dotfiles-export
```

Only allowlisted paths are compared, with no content, bytes, or hashes in output.
The baseline must already exist (the preceding export example creates it).
States are `same`, `changed`, `local_only`, `missing_local`, `missing_both`, and `blocked`.
Exit 0 means the comparison ran (including differences), 2 means blocked input or invocation error.

仅对比明确允许的文件；输出不显示正文、大小或哈希。先创建可信本地基准目录。两侧任一文件命中密钥特征检查或链接检查时标为 `blocked`；不应用、不覆盖。
