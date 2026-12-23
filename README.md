# my-port-scanner

![CI](https://github.com/Lwx-730/my-port-scanner/actions/workflows/ci.yml/badge.svg)

一个基于 Python 标准库的多线程 TCP 端口扫描器。命令行传参、并发扫描、结果有序输出、支持 JSON 导出，零第三方依赖。

> 本项目从零实现，设计参考了 [vinitshahdeo/PortScanner](https://github.com/vinitshahdeo/PortScanner)，并在其基础上修复缺陷、改用现代并发模型与命令行交互。仅用于扫描自己拥有或已获授权的设备。

## 特性

- 纯标准库（`argparse` / `socket` / `concurrent.futures` / `json`），无需 `pip install`
- 线程池并发（`ThreadPoolExecutor`），默认 100 线程，可自定义
- 每个端口带连接超时，不会因过滤端口卡死
- socket 用 `with` 上下文自动关闭，不泄漏文件描述符
- 结果有序输出，附带系统服务名识别（`getservbyport`）
- 支持 `-o json` 导出结构化结果
- 支持 `Ctrl+C` 友好中断

## 环境

- Ubuntu 24.04 LTS / Python 3.12（Python 3.6+ 均可）
- 无需额外依赖

## 用法

```bash
# 扫描 127.0.0.1 的 1~1024 端口
python3 scanner.py 127.0.0.1 -s 1 -e 1024 -t 100

# 自定义端口范围与超时
python3 scanner.py 127.0.0.1 -s 1 -e 8888 -t 100 --timeout 0.5

# 导出 JSON
python3 scanner.py 127.0.0.1 -s 1 -e 1024 -o json > result.json
```

参数说明：

| 参数 | 含义 | 默认值 |
|---|---|---|
| `host` | 目标主机名或 IP（必填） | — |
| `-s, --start` | 起始端口（含） | 1 |
| `-e, --end` | 结束端口（含） | 1024 |
| `-t, --threads` | 最大并发线程数 | 100 |
| `--timeout` | 单次连接超时（秒） | 0.5 |
| `-o, --output` | 输出格式，可选 `json` | 控制台文本 |
| `-h, --help` | 帮助信息 | — |

运行截图（配合 Express 靶机扫出 11 个开放端口）：

![运行截图](assets/demo.png)

文字示例输出：

```
Scanning 127.0.0.1 (127.0.0.1) ports 1-1024, 100 threads, timeout 0.5s
Port 22    Open    (ssh)
Found 1 open port(s) in 0.13s
```

## 设计

五步流水线，每个函数只做一件事：

```
parse_args()   -> 解析命令行参数
resolve_host() -> 域名解析为 IPv4
scan_ports()   -> 生成端口区间，提交线程池并发
scan_port()    -> 单端口 TCP 探测（connect_ex == 0 即开放）
get_service()  -> 端口映射服务名
main()         -> 串联、计时、输出
```

并发部分用 `futures = {pool.submit(scan_port, ...): port}` 建立 future 到端口的映射，`as_completed` 收集结果后排序，兼顾速度与输出稳定性。

## 踩坑记录

复现参考项目并重写过程中真实遇到的问题，记录在此备查：

1. **Python 2 语法**：参考项目 `master` 分支使用 `raw_input`、`print` 语句、`__builtin__`，在 Python 3 下直接语法报错。→ 本项目原生 Python 3。

2. **`cls` 清屏命令**：原脚本用 Windows 的 `cls`，Linux 下无效。→ 本项目不需要清屏。

3. **未定义变量 `new`**：原脚本 `get_absolute_path()` 里 `os.path.join(new, *split_path)` 中 `new` 未定义，会抛 `NameError`；且调用处传入带前导 `/` 的绝对路径。→ 本项目不依赖外部配置文件路径，从根上消除。

4. **`EACCES: permission denied`（最有价值的一个）**：Linux 普通用户不能监听 1024 以下端口。但根因不止数值：`utils/randomNum.js` 用 `Math.floor(Math.random() * (max - min) + min)`，而 `config.json` 里 `low`/`high` 是**带引号的字符串**，`+ min` 变成字符串拼接而非加法，结果恒落在 `0 ~ (high-low)`，把 `low` 改成 `"1024"` 照样会抽到 116、478 这类特权端口。→ 要么去掉引号改成数字，要么像本项目一样用 `argparse type=int` 从源头保证类型正确。

5. **VMware + Ubuntu Server 传文件**：Server 版无桌面，VMware 拖拽功能不可用；装 `open-vm-tools` 也不解决。→ 用共享文件夹（`/mnt/hgfs`）+ `vmhgfs-fuse` 挂载后 `cp`。

6. **VMware 控制台 Shift 上档符号异常**：中文输入法拦截 Shift，导致 vi 的 `:q!` 中 `:`、`!` 打不出来。→ 改用 nano（快捷键走 `Ctrl`）或从 Windows 侧编辑后经共享文件夹传入。

## 与参考项目的对比

| 维度 | vinitshahdeo/PortScanner | my-port-scanner |
|---|---|---|
| Python 版本 | 2（`master`）/ 3（`feature/python3.8` 且有 bug） | 原生 3 |
| 交互 | `raw_input` 写死 | argparse 命令行 |
| 超时 | 无 | 可配置 `--timeout` |
| 并发 | 手写 `threading` + `join` | `ThreadPoolExecutor` |
| 输出 | 乱序、仅开放端口 | 有序 + 服务名 + 可选 JSON |
| 依赖 | Python + Node/Express + Flask | 仅 Python 标准库 |

## 项目结构

```
my-port-scanner/
├── scanner.py                  # 主程序（六块函数，纯标准库）
├── tests/
│   └── test_scanner.py         # 10 个单元测试（unittest，无需联网）
├── .github/workflows/ci.yml    # GitHub Actions：push/PR 自动跑语法检查 + 测试
├── .gitignore                  # 忽略 __pycache__、虚拟环境、输出文件等
├── LICENSE                     # MIT 许可证
├── assets/
│   └── demo.png                # 运行截图（配合 Express 靶机扫出 11 个开放端口）
└── README.md
```

## 测试

用标准库 `unittest`，无需安装 pytest，也不依赖外网（临时监听本地回环端口做验证）：

```bash
python3 -m unittest discover -s tests -v
```

CI 已配置 `.github/workflows/ci.yml`：每次 push 到 `main` 或提 PR，会在 Python 3.10 / 3.11 / 3.12 三个版本上自动跑 `py_compile` + 全部单元测试，README 顶部的徽章会显示通过状态。

## License

[MIT](LICENSE)
