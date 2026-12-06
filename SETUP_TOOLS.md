# SETUP_TOOLS.md — 未随仓库分发的资产与获取方法

工作台完整运行需要 4 个外部工具、1 个私有目录和 1 个本地密钥文件。
它们**不在本仓库里**，原因见下表；本文件说明每一项是什么、为什么不分发、如何自行获取。

| 项 | 体积 | 为什么不分发 |
|---|---|---|
| `tools/MuseScore/` | 441M | 便携版整包，单个文件超出 GitHub 100MB 限制；官方免费提供下载 |
| `tools/cloudflared/` | 53M | 官方随时可下载的二进制，入仓只有体积没有价值 |
| `tools/abcm2ps/` | 3.6M | 开源软件应从源头获取，二进制不入 git |
| `tools/abc2xml/` | 148K | 同上 |
| `tasks/` | — | **演奏者录音与谱面中间产物，涉及个人隐私，永不分发**。工作台支持上传任意音频，缺它不影响使用 |
| `secret.txt` | — | 隐蔽前缀真值（安全凭据类），仅 `secret.txt.example` 模板入仓 |

---

## 1. abcm2ps 8.14.18（ABC → SVG 排谱）

- **作用**：把 ABC 谱渲染成页内 SVG 五线谱（工作台「出图 SVG」按钮的后端）
- **获取**：https://github.com/sshlien/abcm2ps ，checkout tag `8.14.18` 按官方 INSTALL 编译；
  Windows 可用任意工具链，仓库作者的 exe 经 [Cosmopolitan](https://justine.lol/cosmopolitan/) 编译为跨平台单文件
- **放置路径**（`config.py` 按此查找）：`tools/abcm2ps/abcm2ps-8.14.18/abcm2ps.exe`

## 2. abc2xml v269（ABC → MusicXML 桥）

- **作用**：MuseScore 4 已不支持直接导入 ABC，先用它转成 MusicXML 再交给 MuseScore 出 PDF
- **获取**：Jef Moine 的 abcm2ps/abc2svg 发行包内含 `abc2xml.py`，主页 https://moinejf.free.fr/
- **放置路径**：`tools/abc2xml/abc2xml.py`

## 3. MuseScore 4.7.7（MusicXML → PDF）

- **作用**：出 PDF 谱（工作台「导出 PDF」按钮的后端）
- **获取**：https://musescore.org/zh-hans/download 官方免费下载
- **两种放法**（`config.py` 的 `musescore_exe()` 依次探测，任选其一）：
  1. 便携版解压到 `tools/MuseScore/`（可执行文件位于 `tools/MuseScore/App/MuseScore/bin/MuseScore4.exe`）
  2. 标准安装版（默认装到 `C:\Program Files\MuseScore 4\bin\MuseScore4.exe`）

## 4. cloudflared（可选，仅公网访问需要）

- **作用**：`workbench_online.bat` 用它起 Cloudflare Tunnel，把本机 8899 端口映射成公网 HTTPS 地址
- **获取**：https://github.com/cloudflare/cloudflared/releases 下载对应平台二进制
- **放置路径**：`tools/cloudflared/cloudflared.exe`
- **注意**：Quick Tunnel 每次启动地址随机；固定域名需自有域名 + Named Tunnel（`workbench_online.bat` 注释里有 Named 用法）

## 5. secret.txt（隐蔽路径前缀）

工作台整站挂在一个随机前缀下（如 `http://127.0.0.1:8899/<你的串>/`），根路径与猜错路径一律 404——
防护思路是隐身而非上锁：链接泄露即门开，换串重发即重置入口。

```bash
cp secret.txt.example secret.txt   # 然后把占位串改成你自己的随机串（字母数字，≥12 位）
```

不创建该文件时 `config.py` 会回退到默认串并打印警告——本机自用可以不管，公网部署务必换掉。

## 目录结构速查

配置后 `tools/` 长这样：

```
tools/
├── abcm2ps/
│   └── abcm2ps-8.14.18/
│       └── abcm2ps.exe
├── abc2xml/
│   └── abc2xml.py
├── MuseScore/            # 便携版解压目标（或用安装版，无需此目录）
│   └── App/MuseScore/bin/MuseScore4.exe
└── cloudflared/
    └── cloudflared.exe   # 可选
```
