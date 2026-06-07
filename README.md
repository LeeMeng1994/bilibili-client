# B站客户端

基于 PyQt6 WebEngine 的 B站 第三方客户端，内置浏览器，优化观看体验。

## 功能特性

- **内置浏览器** - 基于 Chromium 内核，完整支持 B站 网页功能
- **窗口置顶** - 一键置顶，边看边做其他事
- **全屏支持** - F11 / F 键全屏，Esc 退出
- **系统托盘** - 最小化到托盘，不占用任务栏
- **快捷导航** - 支持 BV 号直接跳转
- **状态记忆** - 自动保存窗口大小和位置

## 快捷键

| 快捷键 | 功能 |
|--------|------|
| F / F11 | 全屏切换 |
| Esc | 退出全屏 |
| Ctrl+L | 聚焦地址栏 |
| Alt+Left | 后退 |
| Alt+Right | 前进 |
| Ctrl+R | 刷新 |
| Ctrl+Shift+T | 置顶切换 |

## 运行方式

### 方式一：直接运行源码

```bash
pip install -r requirements.txt
python main.py
```

### 方式二：构建可执行文件

```bash
pyinstaller build.spec
```

构建完成后在 `dist/` 目录下找到 `B站客户端.exe`。

## 依赖

- Python 3.8+
- PyQt6
- PyQt6-WebEngine

## 注意

- 本客户端仅提供网页浏览功能，不包含视频下载
- 请遵守 B站 用户协议
- 登录、评论、弹幕等功能走 B站 官方网页

## License

MIT