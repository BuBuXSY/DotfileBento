# 🍱 DotfileBento

**Know what changed in your terminal setup before copying it to another machine.**

本地预览、导出和对比终端配置：不扫描整个家目录，不修改原配置，不联网。

| Command | What it does | Writes? |
| --- | --- | --- |
| `plan` | Lists approved, missing and blocked files | No |
| `export` | Copies approved files into a new local directory | Yes, only in the new export |
| `drift` | Compares a local source and baseline without displaying contents | No |

## 🚀 Try it with the included fixture

Run from the repository root with Python **3.10+** (standard library only). Use `python3` if your shell does not provide `python`. The following reads sample files, not your home directory:

```sh
python dotfilebento.py plan --source examples/home
python dotfilebento.py export --source examples/home --out dotfiles-export
python dotfilebento.py drift --source examples/home --against dotfiles-export
```

Look for `"exported": true`, then `"status": "same"` for both fixture files. The Oh My Posh and PowerShell paths are intentionally absent and report `missing_both`. Export refuses an existing destination; use another unused name to rerun it or use the existing export as a drift baseline.

## 🧭 Compare your own setup

Both `--source` and `--against` are local directories. Repeat `--file` to limit a command to specific allowlisted paths:

- `.zshrc`
- `.config/starship.toml`
- `.config/oh-my-posh/theme.omp.json`
- `Documents/PowerShell/Microsoft.PowerShell_profile.ps1`

The list is exact. For example, the PowerShell example covers the listed profile path, not every host, Windows PowerShell path, or redirected Documents folder.

Drift compares bytes, so whitespace and line endings count. Its JSON states are `same`, `changed`, `local_only`, `missing_local`, `missing_both`, and `blocked`. It never prints file contents, hashes, or sizes. A normal report exits 0 even when differences exist; blocked inputs or invalid invocations exit 2.

## 🔐 Before using personal files

- Use trusted local directories. Do not point either side at a shared location another process can modify while the check runs.
- Links, non-UTF-8 data and common credential patterns are refused. The credential check is heuristic; review personal URLs, unusual token names and other sensitive content yourself.
- **Exports are plaintext.** Use a private export destination, particularly on Windows where access is managed through filesystem ACLs. Never publish your home configuration or export folder. Export skips missing files and stops if any selected file is blocked.
- No importing, executing profile code, auto-syncing, or pushing files to GitHub.

中文提示：先运行 `plan` 确认路径；`drift` 只告诉你哪里有差异，不会替你覆盖文件。`export` 不是加密备份，提交代码前别把导出目录一起带上。

## 🧪 Check locally

```sh
python -m unittest -v
```

See [ShellBento](https://github.com/BuBuXSY/ShellBento) for terminal tool installation and system maintenance.
