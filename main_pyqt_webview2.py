import sys
import os
import json
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QStatusBar, QMessageBox, QSystemTrayIcon,
    QMenu, QStyle, QFrame
)
from PyQt6.QtCore import Qt, QUrl, QSettings, QSize, QPoint, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut, QIcon, QAction, QFont

# 使用 win32com 创建 WebView2
import win32com.client
import pythoncom


class WebView2Widget(QFrame):
    """WebView2 控件封装"""
    
    url_changed = pyqtSignal(str)
    load_finished = pyqtSignal(bool)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameStyle(QFrame.Shape.NoFrame)
        
        # 创建 WebBrowser 控件 (IE/Edge 兼容模式)
        self.webview = win32com.client.DispatchEx("Shell.Explorer.2")
        self.webview.Visible = True
        
        # 获取窗口句柄并嵌入 Qt
        from PyQt6.QtGui import QWindow
        
        # 创建 Windows 窗口承载 ActiveX
        self._hwnd = self.webview.HWND
        self._window = QWindow.fromWinId(self._hwnd)
        self._container = QWidget.createWindowContainer(self._window, self)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._container)
        
        self._current_url = ""
        
        # 定时检查 URL 变化
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._check_url)
        self._timer.start(500)
    
    def navigate(self, url):
        """导航到指定 URL"""
        self._current_url = url
        self.webview.Navigate(url)
    
    def go_back(self):
        """后退"""
        try:
            self.webview.GoBack()
        except:
            pass
    
    def go_forward(self):
        """前进"""
        try:
            self.webview.GoForward()
        except:
            pass
    
    def refresh(self):
        """刷新"""
        try:
            self.webview.Refresh()
        except:
            pass
    
    def get_url(self):
        """获取当前 URL"""
        try:
            return self.webview.LocationURL
        except:
            return self._current_url
    
    def _check_url(self):
        """检查 URL 变化"""
        try:
            url = self.webview.LocationURL
            if url and url != self._current_url:
                self._current_url = url
                self.url_changed.emit(url)
        except:
            pass


class BilibiliWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("B站客户端")
        self.setMinimumSize(1280, 800)
        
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
        
        # WebView2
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
        QTimer.singleShot(500, lambda: self.navigate_to("https://www.bilibili.com"))
    
    def create_toolbar(self):
        toolbar = QWidget()
        toolbar.setFixedHeight(40)
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(8, 4, 8, 4)
        toolbar_layout.setSpacing(6)
        
        # 导航按钮
        self.btn_back = QPushButton("←")
        self.btn_back.setFixedSize(36, 28)
        self.btn_back.setToolTip("返回上一页 (Alt+←)")
        self.btn_back.setFont(QFont("Segoe UI", 12))
        self.btn_back.clicked.connect(self.go_back)
        
        self.btn_forward = QPushButton("→")
        self.btn_forward.setFixedSize(36, 28)
        self.btn_forward.setToolTip("前进 (Alt+→)")
        self.btn_forward.setFont(QFont("Segoe UI", 12))
        self.btn_forward.clicked.connect(self.go_forward)
        
        self.btn_refresh = QPushButton("⟳")
        self.btn_refresh.setFixedSize(36, 28)
        self.btn_refresh.setToolTip("刷新 (F5)")
        self.btn_refresh.setFont(QFont("Segoe UI", 12))
        self.btn_refresh.clicked.connect(self.refresh_page)
        
        self.btn_home = QPushButton("🏠")
        self.btn_home.setFixedSize(36, 28)
        self.btn_home.setToolTip("返回首页 (Alt+Home)")
        self.btn_home.setFont(QFont("Segoe UI", 10))
        self.btn_home.clicked.connect(self.go_home)
        
        # 地址栏
        self.address_bar = QLineEdit()
        self.address_bar.setPlaceholderText("输入网址或BV号...")
        self.address_bar.returnPressed.connect(self.on_address_enter)
        
        # 功能按钮
        self.btn_top = QPushButton("📌")
        self.btn_top.setFixedSize(36, 28)
        self.btn_top.setToolTip("窗口置顶")
        self.btn_top.setCheckable(True)
        self.btn_top.setFont(QFont("Segoe UI", 10))
        self.btn_top.clicked.connect(self.toggle_topmost)
        
        self.btn_fullscreen = QPushButton("⛶")
        self.btn_fullscreen.setFixedSize(36, 28)
        self.btn_fullscreen.setToolTip("全屏 (F11)")
        self.btn_fullscreen.setFont(QFont("Segoe UI", 12))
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
        self.webview = WebView2Widget(self)
        self.webview.url_changed.connect(self.on_url_changed)
        self.webview.load_finished.connect(self.on_load_finished)
        self.layout.addWidget(self.webview, 1)
    
    def create_shortcuts(self):
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        QShortcut(QKeySequence("Esc"), self, activated=self.exit_fullscreen)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.address_bar.setFocus)
        QShortcut(QKeySequence("Alt+Left"), self, activated=self.go_back)
        QShortcut(QKeySequence("Alt+Right"), self, activated=self.go_forward)
        QShortcut(QKeySequence("F5"), self, activated=self.refresh_page)
        QShortcut(QKeySequence("Alt+Home"), self, activated=self.go_home)
    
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
            if url.startswith("BV"):
                url = f"https://www.bilibili.com/video/{url}"
            else:
                url = f"https://www.bilibili.com"
        self.webview.navigate(url)
        self.address_bar.setText(url)
    
    def on_address_enter(self):
        text = self.address_bar.text().strip()
        if text:
            self.navigate_to(text)
    
    def on_url_changed(self, url):
        self.address_bar.setText(url)
        self.status_bar.showMessage(url)
    
    def on_load_finished(self, ok):
        self.status_bar.showMessage("加载完成" if ok else "加载失败")
    
    def go_back(self):
        self.webview.go_back()
    
    def go_forward(self):
        self.webview.go_forward()
    
    def go_home(self):
        self.navigate_to("https://www.bilibili.com")
    
    def refresh_page(self):
        self.webview.refresh()
    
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
        size = self.settings.value("window/size", QSize(1280, 800))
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
    
    window = BilibiliWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()