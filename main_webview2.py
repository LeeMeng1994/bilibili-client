import sys
import os
import json
import webview
from pathlib import Path

# 窗口配置
WINDOW_TITLE = "B站客户端"
WINDOW_URL = "https://www.bilibili.com"
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 800

# 全局状态
window = None

# JS 注入：强制所有跳转在当前页打开（优化版，减少性能开销）
LINK_INTERCEPT_JS = """
(function() {
    if (window.__bili_interceptor_installed) return;
    window.__bili_interceptor_installed = true;
    
    // 拦截 window.open
    var originalOpen = window.open;
    window.open = function(url, target, features) {
        if (url) window.location.href = url;
        return window;
    };
    
    // 拦截 location 方法
    window.location.assign = function(url) { window.location.href = url; };
    window.location.replace = function(url) { window.location.href = url; };
    
    // 使用事件委托，减少监听器数量
    document.addEventListener('click', function(e) {
        var el = e.target;
        // 向上查找 3 层，减少遍历开销
        for (var i = 0; i < 3 && el; i++) {
            if (el.tagName === 'A') {
                var href = el.href;
                var target = el.getAttribute('target');
                if (href && target === '_blank') {
                    e.preventDefault();
                    window.location.href = href;
                    return;
                }
                break;
            }
            // 检查 data-url
            var dataUrl = el.getAttribute('data-url');
            if (dataUrl) {
                e.preventDefault();
                window.location.href = dataUrl;
                return;
            }
            el = el.parentElement;
        }
    }, true);
    
    // 使用 MutationObserver 替代定时器，性能更好
    var observer = new MutationObserver(function(mutations) {
        var links = document.querySelectorAll('a[target="_blank"]');
        for (var i = 0; i < links.length; i++) {
            links[i].setAttribute('target', '_self');
        }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    
    console.log('B站客户端: 链接拦截器已安装');
})();
"""

# 工具栏 HTML
TOOLBAR_HTML = """
<div id="bili-toolbar" style="
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    height: 40px;
    background: #1a1a2e;
    color: white;
    display: flex;
    align-items: center;
    padding: 0 10px;
    z-index: 999999;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    font-size: 14px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
">
    <button onclick="pywebview.api.go_back()" style="
        background: #16213e;
        border: 1px solid #0f3460;
        color: white;
        padding: 6px 12px;
        margin-right: 5px;
        border-radius: 4px;
        cursor: pointer;
        font-size: 16px;
    " title="返回">←</button>
    <button onclick="pywebview.api.go_forward()" style="
        background: #16213e;
        border: 1px solid #0f3460;
        color: white;
        padding: 6px 12px;
        margin-right: 5px;
        border-radius: 4px;
        cursor: pointer;
        font-size: 16px;
    " title="前进">→</button>
    <button onclick="pywebview.api.go_home()" style="
        background: #16213e;
        border: 1px solid #0f3460;
        color: white;
        padding: 6px 12px;
        margin-right: 5px;
        border-radius: 4px;
        cursor: pointer;
        font-size: 14px;
    " title="首页">🏠</button>
    <button onclick="pywebview.api.refresh()" style="
        background: #16213e;
        border: 1px solid #0f3460;
        color: white;
        padding: 6px 12px;
        margin-right: 10px;
        border-radius: 4px;
        cursor: pointer;
        font-size: 16px;
    " title="刷新">⟳</button>
    <input type="text" id="bili-url" placeholder="输入网址或BV号..." style="
        flex: 1;
        background: #16213e;
        border: 1px solid #0f3460;
        color: white;
        padding: 6px 10px;
        border-radius: 4px;
        margin-right: 10px;
        font-size: 13px;
    " onkeydown="if(event.key==='Enter')pywebview.api.navigate(this.value)">
    <button onclick="pywebview.api.toggle_topmost()" style="
        background: #16213e;
        border: 1px solid #0f3460;
        color: white;
        padding: 6px 12px;
        margin-right: 5px;
        border-radius: 4px;
        cursor: pointer;
        font-size: 14px;
    " title="置顶">📌</button>
    <button onclick="pywebview.api.toggle_fullscreen()" style="
        background: #16213e;
        border: 1px solid #0f3460;
        color: white;
        padding: 6px 12px;
        border-radius: 4px;
        cursor: pointer;
        font-size: 16px;
    " title="全屏">⛶</button>
</div>
<div style="height: 40px;"></div>
"""

# 注入工具栏的 JS
INJECT_TOOLBAR_JS = """
(function() {
    if (document.getElementById('bili-toolbar')) return;
    
    var div = document.createElement('div');
    div.innerHTML = `%s`;
    document.body.insertBefore(div.firstElementChild, document.body.firstChild);
    
    // 调整页面顶部留白
    var style = document.createElement('style');
    style.textContent = `
        body { padding-top: 40px !important; }
        #bili-toolbar { position: fixed !important; }
    `;
    document.head.appendChild(style);
})();
""" % TOOLBAR_HTML.replace('`', '\\`').replace('$', '\\$')


def get_script_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_user_data_dir():
    """获取 WebView2 用户数据目录，用于持久化 Cookie 和缓存
    
    使用 %APPDATA% 目录，避免打包时包含用户数据
    """
    app_data = os.environ.get('APPDATA', os.path.expanduser('~'))
    data_dir = os.path.join(app_data, 'bilibili-client', 'data')
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
    return data_dir


def load_settings():
    settings_file = os.path.join(get_script_dir(), 'settings.json')
    if os.path.exists(settings_file):
        try:
            with open(settings_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {}


def save_settings(settings):
    settings_file = os.path.join(get_script_dir(), 'settings.json')
    try:
        with open(settings_file, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
    except:
        pass


def inject_js():
    """注入 JS 拦截链接和工具栏（延迟注入，减少页面加载压力）"""
    global window
    if window:
        try:
            # 延迟 500ms 注入，避免页面加载时竞争
            window.evaluate_js("""
                setTimeout(function() {
                    """ + LINK_INTERCEPT_JS.replace('"""', '"') + """
                    """ + INJECT_TOOLBAR_JS.replace('"""', '"') + """
                }, 500);
            """)
        except Exception as e:
            print(f"JS注入失败: {e}")


class API:
    """暴露给 JS 调用的 API"""
    
    def go_back(self):
        global window
        if window:
            window.evaluate_js('history.back()')
        return "返回"
    
    def go_forward(self):
        global window
        if window:
            window.evaluate_js('history.forward()')
        return "前进"
    
    def go_home(self):
        global window
        if window:
            window.load_url(WINDOW_URL)
        return "首页"
    
    def refresh(self):
        global window
        if window:
            window.evaluate_js('location.reload()')
        return "刷新"
    
    def navigate(self, url):
        global window
        if window:
            if not url.startswith(('http://', 'https://')):
                if url.startswith('BV'):
                    url = f'https://www.bilibili.com/video/{url}'
                else:
                    url = WINDOW_URL
            window.load_url(url)
        return f"导航到: {url}"
    
    def toggle_topmost(self):
        global window
        if window:
            # pywebview 不支持直接设置置顶，需要重新创建窗口
            # 这里用 evaluate_js 提示用户
            window.evaluate_js("alert('置顶功能需要重启窗口')")
        return "置顶"
    
    def toggle_fullscreen(self):
        global window
        if window:
            window.toggle_fullscreen()
        return "全屏"


def on_loaded():
    """页面加载完成回调"""
    print("页面加载完成，注入脚本")
    inject_js()


def on_closing():
    """窗口关闭回调"""
    settings = load_settings()
    if window:
        try:
            settings['width'] = window.width
            settings['height'] = window.height
            settings['x'] = window.x
            settings['y'] = window.y
        except:
            pass
    save_settings(settings)
    print("窗口关闭，设置已保存")


def create_window():
    global window
    
    settings = load_settings()
    width = settings.get('width', WINDOW_WIDTH)
    height = settings.get('height', WINDOW_HEIGHT)
    x = settings.get('x', None)
    y = settings.get('y', None)
    
    api = API()
    
    window = webview.create_window(
        title=WINDOW_TITLE,
        url=WINDOW_URL,
        width=width,
        height=height,
        x=x,
        y=y,
        min_size=(800, 600),
        confirm_close=False,
        js_api=api,
    )
    
    window.events.loaded += on_loaded
    window.events.closing += on_closing
    
    # 配置 WebView2 用户数据目录，持久化 Cookie 和登录状态
    user_data_dir = get_user_data_dir()
    
    webview.start(
        debug=False,
        http_server=False,
        gui='edgechromium',
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
        private_mode=False,
        storage_path=user_data_dir,
    )


def main():
    create_window()


if __name__ == '__main__':
    main()