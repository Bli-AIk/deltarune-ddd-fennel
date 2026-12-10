# love2d-fennel-helix

基于 [TheBlob42/love2d-fennel-neovim](https://github.com/TheBlob42/love2d-fennel-neovim) 改造的 **Love2D + Fennel + evil-helix + Zellij** 开发模板：
- 去除 Neovim / Conjure 依赖，REPL 由独立进程运行并交由 Zellij 托管
- 保留交互式 REPL 与热重载能力，支持从 `evil-helix` 直接发送代码和重载模块
- 内置 `flsproject.fnl` 与项目级 `.helix/languages.toml`，开箱即用 `fennel-ls` 与 `fnlfmt`

## 目录结构

- `main.lua`：加载嵌入式 `lib/fennel.lua` 并引导 `game.fnl`
- `game.fnl`：Love2D 游戏入口（全局 `state` 表在热重载时保留状态）
- `lib/stdio.fnl`：非阻塞双通道 REPL（支持 `stdin` 手动交互 + 可选 `.repl.fifo` 外部注入）
- `flsproject.fnl`：`fennel-ls` 项目配置（识别 `love` 全局符号与 `lib/` 路径）
- `.helix/languages.toml`：项目级 Helix Fennel 缩进与保存自动格式化配置
- `conf.lua`：Love2D 窗口配置（Hyprland 布局自动读取其中的 `width`/`height`）
- `justfile`：常用任务入口（`just start` / `just hypr` / `just run` / `just repl` / `just build`）
- `workspace.kdl`：Zellij 布局（编辑器 + REPL + 常规终端 + 右侧竖栏 AI 助手）
- `scripts/start.sh`：一键创建或重连 Zellij 工作区
- `scripts/hypr-start.sh` / `scripts/hypr-layout.py`：Hyprland 原生工作区启动与按游戏分辨率精确排版
- `scripts/build.sh`：构建 Linux / Windows (win64) 发布包
- `scripts/repl.sh`：用 `rlwrap` + `.repl.fifo` 启动 Love2D 与 Fennel REPL
- `scripts/repl-send`：把 stdin 或参数发送到运行中的 REPL
- `scripts/repl-reload`：将 `.fnl` 路径转换为模块名并发送 `,reload <mod>`

## 快速开始

```bash
just start        # 进入 Zellij 开发工作区（等价于 ./scripts/start.sh）
just hypr         # 接管当前 Hyprland 工作区（自动关闭启动终端，右下角放游戏窗口）
just hypr-layout  # 按 conf.lua 中的游戏分辨率重新对齐当前 Hyprland 工作区
just run          # 直接运行游戏（love .）
just repl         # 单独启动交互式 REPL（./scripts/repl.sh）
just build        # 构建当前系统发布包（默认本机，Linux -> dist/linux）
just build linux  # 显式构建 Linux 发布包
just build win    # 显式构建 Windows (win64) 发布包（首次会缓存官方 runtime）
just build all    # 同时构建 Linux 与 Windows 发布包
```

### Hyprland 工作区布局（`just hypr`）

以 `conf.lua` 中的游戏分辨率 `Gw × Gh`（默认 `800×600`）为锚点自动适配其余 4 个 `kitty` 窗口：

```text
+-----------------------------------+-----------------------+
|        Editor (evil-helix)        |     AI Assistant      |
|          宽 = W - Gw              |       宽 = Gw         |
+-----------------+-----------------+       高 = H - Gh     |
|  Fennel REPL    |    Terminal     +-----------------------+
|  (按 Enter 重启) |    (kitty)      |   Love2D 游戏窗口      |
|                 |                 |   右下角，精确 Gw×Gh   |
+-----------------+-----------------+-----------------------+
```

Zellij 会打开以下布局：

```text
+-----------------------------------+-------------------+
|                                   |                   |
|        Editor (evil-helix)        |                   |
|             (68% x 72%)           |   AI Assistant    |
|                                   |     (32% x 100%)  |
+-----------------+-----------------+                   |
|  Fennel REPL    |    Terminal     |                   |
|  (./scripts/    |    (shell)      |                   |
|   repl.sh)      |                 |                   |
+-----------------+-----------------+-------------------+
```

> 提示：如果在 `Fennel REPL` 窗格里关闭了 Love2D 窗口，窗格会保留；切到该窗格按 `Enter` 即可一键重启。

## REPL 与热重载用法

### 1. 在 REPL 窗格直接交互

```fennel
(set state.x 200)
(set state.text "Live from REPL!")
,reload game
```

### 2. 从命令行或 evil-helix 发送代码

在常规终端中：

```bash
./scripts/repl-send '(set state.x 120)'
./scripts/repl-reload game.fnl
```

在 `evil-helix` 中（无需改全局配置即可直接使用）：
- **求值当前选区**：选中表达式后执行 `:pipe-to ./scripts/repl-send`
- **热重载当前文件**：执行 `:sh ./scripts/repl-reload %{buffer_name}`

如果你希望绑定成一键快捷键，可以把下面几行加到 `~/.config/helix/config.toml` 的 `[keys.normal.space]` / `[keys.select.space]` 下（例如 `Space e s` 发送选区、`Space e r` 热重载当前文件）：

```toml
[keys.normal.space.e]
r = ":sh ./scripts/repl-reload %{buffer_name}"

[keys.select.space.e]
s = ":pipe-to ./scripts/repl-send"
r = ":sh ./scripts/repl-reload %{buffer_name}"
```
