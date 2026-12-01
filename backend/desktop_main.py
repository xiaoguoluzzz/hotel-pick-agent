"""Windows 桌面独立版启动入口（原生独立窗口模式）：
- 无命令行黑框（兼容 PyInstaller --noconsole，日志自动写入 data/desktop.log）
- 后台守护线程启动本机 FastAPI + SQLite 服务
- 主线程通过 pywebview（Windows 内置 Edge WebView2）渲染原生独立桌面软件窗口
- 关闭窗口即自动停止后台服务并干净退出进程
"""
from __future__ import annotations

import ctypes
import logging
import multiprocessing
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser

APP_TITLE = "酒店优选智能体"


def _enable_windows_dpi_and_appid() -> None:
    """开启 Windows 高分屏清晰缩放，并绑定独立任务栏分组 ID。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("HotelPick.Desktop.Standalone")
    except Exception:  # noqa: BLE001
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # noqa: BLE001
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


def _show_error_box(title: str, message: str) -> None:
    """在无控制台窗口模式下弹出原生 Windows 错误提示框（自动化自检模式下跳过阻塞弹窗）。"""
    if (
        sys.platform == "win32"
        and os.environ.get("HOTELPICK_NO_BROWSER") != "1"
        and not (os.environ.get("HOTELPICK_GUI_AUTOCLOSE_SEC") or "").strip()
    ):
        try:
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
        except Exception:  # noqa: BLE001
            pass


def _setup_streams_and_logging(data_dir: Path) -> None:
    """在 --noconsole 模式下 sys.stdout/stderr 为 None，重定向到本地日志文件防止库调用报错。"""
    log_path = data_dir / "desktop.log"
    try:
        log_stream = open(log_path, mode="a", encoding="utf-8", buffering=1, errors="replace")  # noqa: SIM115
        if sys.stdout is None:
            sys.stdout = log_stream
        if sys.stderr is None:
            sys.stderr = log_stream
    except OSError:
        pass

    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except Exception:  # noqa: BLE001
                pass

    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def _pick_port(host: str = "127.0.0.1", start: int = 18765, end: int = 18796) -> int:
    """优先使用 HOTELPICK_PORT；否则在 18765..18795 中选择首个未被占用的本机端口。"""
    env_port = (os.environ.get("HOTELPICK_PORT") or "").strip()
    if env_port:
        return int(env_port)

    excl_opt = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
    for port in range(start, end):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.settimeout(0.15)
            if probe.connect_ex((host, port)) == 0:
                continue
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as binder:
                if excl_opt is not None:
                    binder.setsockopt(socket.SOL_SOCKET, excl_opt, 1)
                binder.bind((host, port))
                return port
        except OSError:
            continue

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as fallback:
        fallback.bind((host, 0))
        return int(fallback.getsockname()[1])


def _wait_until_healthy(health_url: str, timeout_sec: float = 20.0) -> bool:
    """轮询本机 /api/health（强制绕过系统代理），等待后台服务就绪。"""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            with opener.open(health_url, timeout=1.0) as resp:
                if getattr(resp, "status", 0) == 200:
                    return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.15)
    return False


def _fallback_chromeless_app_window(url: str) -> bool:
    """极少数老旧系统缺少 WebView2 运行时，降级使用 Edge/Chrome --app 独立无地址栏应用窗口。"""
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for exe in candidates:
        if exe and Path(exe).is_file():
            try:
                proc = subprocess.Popen([exe, f"--app={url}", "--window-size=1280,840"])
                proc.wait()
                return True
            except OSError:
                continue
    webbrowser.open(url)
    return False


def main() -> None:
    _enable_windows_dpi_and_appid()

    # 必须在导入 app.* 之前固定桌面运行模式与本地 SQLite 数据路径
    os.environ["APP_MODE"] = "desktop"

    from app.core.paths import user_data_dir

    data_dir = user_data_dir()
    _setup_streams_and_logging(data_dir)

    if not (os.environ.get("DATABASE_URL") or "").strip():
        db_posix = (data_dir / "hotelpick.db").as_posix()
        os.environ["DATABASE_URL"] = f"sqlite:///{db_posix}"

    port = _pick_port()
    base_url = f"http://127.0.0.1:{port}/"
    health_url = f"http://127.0.0.1:{port}/api/health"

    import uvicorn
    from app.main import create_app

    config = uvicorn.Config(
        create_app(mode_override="desktop"),
        host="127.0.0.1",
        port=port,
        log_level="warning",
        log_config=None,  # 关键：避免 --noconsole 下访问 NoneType.isatty()
    )
    server = uvicorn.Server(config)
    # 后台线程运行 uvicorn，主线程保留给原生 GUI 消息循环
    server.install_signal_handlers = lambda: None  # type: ignore[method-assign]
    server_thread = threading.Thread(target=server.run, name="hotelpick-api", daemon=True)
    server_thread.start()

    if not _wait_until_healthy(health_url, timeout_sec=20.0):
        raise RuntimeError("本地智能体服务启动超时，请查看 data/desktop.log 排查原因。")

    # 模式 1：打包自检纯接口模式（不弹任何窗口）
    if os.environ.get("HOTELPICK_NO_BROWSER") == "1":
        stop_event = threading.Event()

        def _handle_stop(_signum: int, _frame: object) -> None:
            stop_event.set()

        signal.signal(signal.SIGTERM, _handle_stop)
        signal.signal(signal.SIGINT, _handle_stop)
        try:
            while not stop_event.is_set() and server_thread.is_alive():
                time.sleep(0.2)
        finally:
            server.should_exit = True
            server_thread.join(timeout=3.0)
        return

    # 模式 2：正常双击启动 -> 打开原生 Windows 独立桌面窗口（无地址栏、无黑框）
    auto_close_raw = (os.environ.get("HOTELPICK_GUI_AUTOCLOSE_SEC") or "").strip()
    auto_close_sec = float(auto_close_raw) if auto_close_raw else 0.0

    try:
        import webview

        webview.settings["ALLOW_DOWNLOADS"] = True
        window = webview.create_window(
            title=APP_TITLE,
            url=base_url,
            width=1280,
            height=840,
            min_size=(960, 640),
            background_color="#F6F8F7",
            text_select=True,
        )

        def _on_page_loaded() -> None:
            if auto_close_sec > 0:
                def _delayed_close() -> None:
                    time.sleep(auto_close_sec)
                    try:
                        window.destroy()
                    except Exception:  # noqa: BLE001
                        pass

                threading.Thread(target=_delayed_close, daemon=True).start()

        if auto_close_sec > 0:
            window.events.loaded += _on_page_loaded

        webview_storage = data_dir / "webview_cache"
        webview_storage.mkdir(parents=True, exist_ok=True)
        webview.start(
            gui="edgechromium",
            private_mode=False,
            storage_path=str(webview_storage),
        )
    except Exception as exc:  # noqa: BLE001
        logging.warning("WebView2 原生窗口启动失败，尝试独立应用窗口降级：%s", exc)
        if auto_close_sec > 0:
            raise
        if not _fallback_chromeless_app_window(base_url):
            # 若最终退化到普通浏览器打开，则保持后台服务存活直至被结束
            while server_thread.is_alive():
                time.sleep(1.0)
    finally:
        server.should_exit = True
        server_thread.join(timeout=2.0)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    try:
        main()
        os._exit(0)
    except KeyboardInterrupt:
        os._exit(0)
    except Exception as exc:  # noqa: BLE001
        err_detail = traceback.format_exc()
        try:
            sys.stderr.write(f"\n[启动异常]\n{err_detail}\n")
            sys.stderr.flush()
        except Exception:  # noqa: BLE001
            pass
        _show_error_box(f"{APP_TITLE} - 启动失败", f"程序启动遇到问题：\n{exc}")
        os._exit(1)
