import sys
import json
import os
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QProgressBar, QStatusBar,
    QMessageBox, QFileDialog, QSystemTrayIcon, QMenu, QStyle
)
from PyQt6.QtCore import Qt, QUrl, QSettings, QSize, QPoint
from PyQt6.QtGui import QKeySequence, QShortcut, QIcon, QAction
from PyQt6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage
from PyQt6.QtWebEngineWidgets import QWebEngineView


class WebPage(QWebEnginePage):
    """自定义 WebPage，处理链接点击导航"""
    
    def __init__(self, profile, parent=None):
        super().__init__(profile, parent)
        self._window = parent
    
    def acceptNavigationRequest(self, url, nav_type, is_main_frame):
        # 允许所有导航请求
        if is_main_frame:
            # 更新地址栏
            if self._window and hasattr(self._window, 'address_bar'):
                self._window.address_bar.setText(url.toString())
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)
    
    def createWindow(self, window_type):
        # 处理新窗口请求（如 target="_blank"）
        # 在当前页面打开
        return self


class BilibiliWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("B站客户端")
        self.setMinimumSize(1200, 800)
        
        # 配置文件
        self.settings = QSettings("BilibiliClient", "Settings")
        self.load_window_state()
        
        # 创建主部件
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QVBoxLayout(self.central_widget)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        
        # 工具栏
        self.create_toolbar()
        
        # WebView
        self.create_webview()
        
        # 状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("就绪")
        
        # 快捷键
        self.create_shortcuts()
        
        # 系统托盘
        self.create_tray_icon()
        
        # 加载首页
        self.navigate_to("https://www.bilibili.com")
    
    def create_toolbar(self):
        toolbar = QWidget()
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(8, 4, 8, 4)
        toolbar_layout.setSpacing(4)
        
        # 导航按钮
        self.btn_back = QPushButton("<-")
        self.btn_back.setFixedSize(32, 28)
        self.btn_back.setToolTip("后退")
        self.btn_back.clicked.connect(self.go_back)
        
        self.btn_forward = QPushButton("->")
        self.btn_forward.setFixedSize(32, 28)
        self.btn_forward.setToolTip("前进")
        self.btn_forward.clicked.connect(self.go_forward)
        
        self.btn_refresh = QPushButton("O")
        self.btn_refresh.setFixedSize(32, 28)
        self.btn_refresh.setToolTip("刷新")
        self.btn_refresh.clicked.connect(self.refresh_page)
        
        self.btn_home = QPushButton("H")
        self.btn_home.setFixedSize(32, 28)
        self.btn_home.setToolTip("首页")
        self.btn_home.clicked.connect(lambda: self.navigate_to("https://www.bilibili.com"))
        
        # 地址栏
        self.address_bar = QLineEdit()
        self.address_bar.setPlaceholderText("输入网址或BV号...")
        self.address_bar.returnPressed.connect(self.on_address_enter)
        
        # 功能按钮
        self.btn_top = QPushButton("T")
        self.btn_top.setFixedSize(32, 28)
        self.btn_top.setToolTip("窗口置顶")
        self.btn_top.setCheckable(True)
        self.btn_top.clicked.connect(self.toggle_topmost)
        
        self.btn_fullscreen = QPushButton("F")
        self.btn_fullscreen.setFixedSize(32, 28)
        self.btn_fullscreen.setToolTip("全屏 (F)")
        self.btn_fullscreen.clicked.connect(self.toggle_fullscreen)
        
        # 添加到布局
        toolbar_layout.addWidget(self.btn_back)
        toolbar_layout.addWidget(self.btn_forward)
        toolbar_layout.addWidget(self.btn_refresh)
        toolbar_layout.addWidget(self.btn_home)
        toolbar_layout.addWidget(self.address_bar, 1)
        toolbar_layout.addWidget(self.btn_top)
        toolbar_layout.addWidget(self.btn_fullscreen)
        
        self.layout.addWidget(toolbar)
    
    def create_webview(self):
        # 配置 WebEngine
        profile = QWebEngineProfile.defaultProfile()
        profile.setHttpUserAgent(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 Edg/132.0.0.0"
        )
        
        self.webview = QWebEngineView()
        # 使用自定义 WebPage
        page = WebPage(profile, self)
        self.webview.setPage(page)
        
        # 连接信号
        self.webview.urlChanged.connect(self.on_url_changed)
        self.webview.loadProgress.connect(self.on_load_progress)
        self.webview.loadFinished.connect(self.on_load_finished)
        self.webview.titleChanged.connect(self.setWindowTitle)
        
        self.layout.addWidget(self.webview, 1)
    
    def create_shortcuts(self):
        # F11 全屏
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        # F 全屏（B站播放器习惯）
        QShortcut(QKeySequence("F"), self, activated=self.toggle_fullscreen)
        # Esc 退出全屏
        QShortcut(QKeySequence("Esc"), self, activated=self.exit_fullscreen)
        # Ctrl+L 聚焦地址栏
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.address_bar.setFocus)
        # Alt+Left 后退
        QShortcut(QKeySequence("Alt+Left"), self, activated=self.go_back)
        # Alt+Right 前进
        QShortcut(QKeySequence("Alt+Right"), self, activated=self.go_forward)
        # Ctrl+R 刷新
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self.refresh_page)
        # Ctrl+Shift+T 置顶切换
        QShortcut(QKeySequence("Ctrl+Shift+T"), self, activated=self.btn_top.click)
    
    def create_tray_icon(self):
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
        
        tray_menu = QMenu()
        show_action = QAction("显示", self)
        show_action.triggered.connect(self.show_normal)
        
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.quit_app)
        
        tray_menu.addAction(show_action)
        tray_menu.addSeparator()
        tray_menu.addAction(quit_action)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.on_tray_activated)
        self.tray_icon.show()
    
    def navigate_to(self, url):
        if not url.startswith(("http://", "https://")):
            # 可能是 BV 号
            if url.startswith("BV"):
                url = f"https://www.bilibili.com/video/{url}"
            else:
                url = f"https://www.bilibili.com"
        self.webview.setUrl(QUrl(url))
    
    def on_address_enter(self):
        text = self.address_bar.text().strip()
        if text:
            self.navigate_to(text)
    
    def on_url_changed(self, url):
        self.address_bar.setText(url.toString())
        self.btn_back.setEnabled(self.webview.history().canGoBack())
        self.btn_forward.setEnabled(self.webview.history().canGoForward())
    
    def on_load_progress(self, progress):
        self.status_bar.showMessage(f"加载中... {progress}%")
    
    def on_load_finished(self, ok):
        if ok:
            self.status_bar.showMessage("完成")
        else:
            self.status_bar.showMessage("加载失败")
    
    def go_back(self):
        self.webview.back()
    
    def go_forward(self):
        self.webview.forward()
    
    def refresh_page(self):
        self.webview.reload()
    
    def toggle_topmost(self):
        if self.btn_top.isChecked():
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            self.btn_top.setToolTip("取消置顶")
        else:
            self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint)
            self.btn_top.setToolTip("窗口置顶")
        self.show()
    
    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.status_bar.show()
        else:
            self.showFullScreen()
            self.status_bar.hide()
    
    def exit_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.status_bar.show()
    
    def show_normal(self):
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()
    
    def on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_normal()
    
    def closeEvent(self, event):
        if self.tray_icon.isVisible():
            self.hide()
            self.tray_icon.showMessage(
                "B站客户端",
                "程序已最小化到托盘，双击图标可恢复",
                QSystemTrayIcon.MessageIcon.Information,
                2000
            )
            event.ignore()
        else:
            self.save_window_state()
            event.accept()
    
    def quit_app(self):
        self.save_window_state()
        self.tray_icon.hide()
        QApplication.quit()
    
    def load_window_state(self):
        size = self.settings.value("window/size", QSize(1200, 800))
        pos = self.settings.value("window/pos", QPoint(100, 100))
        self.resize(size)
        self.move(pos)
    
    def save_window_state(self):
        self.settings.setValue("window/size", self.size())
        self.settings.setValue("window/pos", self.pos())


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("B站客户端")
    app.setQuitOnLastWindowClosed(False)
    
    # 检查 WebEngine
    try:
        from PyQt6.QtWebEngineWidgets import QWebEngineView
    except ImportError:
        QMessageBox.critical(
            None, "错误",
            "缺少 PyQt6-WebEngine 组件\n\n"
            "请运行: pip install PyQt6 PyQt6-WebEngine"
        )
        sys.exit(1)
    
    window = BilibiliWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()