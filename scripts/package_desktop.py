"""一键构建 Windows 原生独立窗口桌面版（无黑框 --noconsole + 品牌图标 + WebView2 独立窗口 + 真机双冒烟校验）。

用法：
    python scripts/package_desktop.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
SITE_DIR = ROOT_DIR / "官网"
SITE_DIST_DIR = SITE_DIR / "dist"
DESKTOP_STATIC_DIR = BACKEND_DIR / "app" / "desktop_static"
HOTELS_JSON = BACKEND_DIR / "app" / "data" / "hotels.json"
LAUNCHER_SCRIPT = BACKEND_DIR / "desktop_main.py"

BUILD_ROOT = ROOT_DIR / ".build_desktop"
SPEC_DIR = BUILD_ROOT / "spec"
WORK_DIR = BUILD_ROOT / "work"
DIST_DIR = BUILD_ROOT / "dist"
ICON_PATH = BUILD_ROOT / "hotelpick.ico"
APP_NAME = "酒店优选智能体"
ZIP_TOP_FOLDER = "酒店优选智能体-桌面版"

PUBLIC_DOWNLOAD_ZIP = SITE_DIR / "public" / "downloads" / "HotelPick-Desktop-Win64.zip"
DIST_DOWNLOAD_ZIP = SITE_DIST_DIR / "downloads" / "HotelPick-Desktop-Win64.zip"

HIDDEN_IMPORTS = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "sqlalchemy.dialects.sqlite",
    "bottle",
    "proxy_tools",
    "webview",
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
    "clr",
]

COLLECT_ALL_PACKAGES = [
    "pythonnet",
    "clr_loader",
]

EXCLUDED_MODULES = [
    "webview.platforms.qt",
    "webview.platforms.gtk",
    "webview.platforms.cocoa",
    "webview.platforms.android",
    "webview.platforms.cef",
    "webview.platforms.mshtml",
    "numpy",
    "pandas",
    "scipy",
    "matplotlib",
    "tkinter",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "qtpy",
    "IPython",
    "jupyter",
    "notebook",
    "PIL",
    "sklearn",
    "torch",
    "torchvision",
    "zmq",
    "pymysql",
    "cryptography",
    "pytest",
    "babel",
    "bokeh",
    "dask",
    "h5py",
    "lxml",
    "numba",
    "openpyxl",
    "pyarrow",
    "pygame",
    "paramiko",
    "botocore",
    "boto3",
    "fsspec",
    "docutils",
    "sphinx",
    "sqlalchemy.dialects.postgresql",
    "sqlalchemy.dialects.oracle",
    "sqlalchemy.dialects.mssql",
]

README_TEXT = """============================================================
  酒店优选智能体 · Windows 独立桌面客户端（免安装绿色版）
============================================================

欢迎使用「酒店优选智能体」Windows 桌面客户端！
本程序为原生独立桌面窗口软件（无需安装 Python/数据库，不弹命令行黑框，不占用浏览器标签页），
支持配置您自己的大模型 API Key，不限对话次数，数据保存在您的电脑本地。

【三步快速上手】

第 1 步：完整解压本压缩包
  请将整个「酒店优选智能体-桌面版」文件夹解压到桌面或任意磁盘目录
  （请勿直接在压缩包预览器内双击，保持 `_internal` 文件夹与主程序在同一目录）。

第 2 步：双击启动「酒店优选智能体.exe」
  双击带绿色图标的 `酒店优选智能体.exe`，即可直接打开独立的桌面软件窗口。
  * 若 Windows SmartScreen 首次提示“Windows 已保护你的电脑”，点击「更多信息」→「仍要运行」即可。
  * 使用完毕后直接点击软件窗口右上角「×」即可完全退出，后台不留驻留进程。

第 3 步：配置您的大模型 API Key 开始选店
  首次启动软件会自动弹出「大模型 API 设置」窗口（也可随时点右上角「API 设置」）：
  - 支持一键切换 DeepSeek（推荐）、通义千问、Kimi、智谱 GLM 或自定义 OpenAI 兼容接口；
  - 粘贴您自己的 API Key，点击「测试并保存」即可在本地无限次选店；
  - 点击软件顶栏「酒店库」按钮，可随时从云端公开目录增量同步最新扩充的城市与酒店数据；
  - 点击推荐酒店卡片上的「查看来源」，会自动调用系统浏览器打开对应酒店详情页。

【本机数据与隐私说明】
  - 您的 API Key、历史对话与长期偏好仅保存在程序同级 `data/` 目录下（`llm_config.json` 与 `hotelpick.db`），绝不会上传至任何服务器。
  - 后续更新软件版本时，保留原有的 `data/` 文件夹即可完整继承所有历史会话与配置。
  - 问题反馈与联系邮箱：18316821570@163.com
"""


def _resolve_pyinstaller_python() -> Path:
    """定位同时安装有 PyInstaller、pywebview 与后端运行依赖的 Python 解释器。"""
    candidates: list[Path] = []
    env_py = (os.environ.get("PYINSTALLER_PYTHON") or "").strip()
    if env_py:
        candidates.append(Path(env_py))
    candidates.append(Path(sys.executable))
    candidates.append(Path(r"C:\Users\Xiaoguo Lu\anaconda3\python.exe"))

    for py in candidates:
        if not py.is_file():
            continue
        chk = subprocess.run(
            [
                str(py),
                "-c",
                "import PyInstaller, webview, fastapi, uvicorn, sqlalchemy, pydantic_settings, httpx",
            ],
            capture_output=True,
            text=True,
        )
        if chk.returncode == 0:
            return py

    raise RuntimeError("未找到同时安装 PyInstaller、pywebview 与后端依赖的 Python 解释器。")


def _generate_brand_ico(python_exe: Path, out_ico: Path) -> Path:
    """使用构建环境中的 Pillow 绘制高清多尺寸品牌图标 (.ico)，打包时排除 PIL 不增体积。"""
    out_ico.parent.mkdir(parents=True, exist_ok=True)
    code = f"""
from PIL import Image, ImageDraw

size = 512
img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# 品牌深绿圆角底板 (#0E6B52)
draw.rounded_rectangle([16, 16, 496, 496], radius=108, fill=(14, 107, 82, 255))
# 顶部信号金黄横条 (#E8B40F)
draw.rounded_rectangle([88, 104, 424, 168], radius=32, fill=(232, 180, 15, 255))
# 白色床头与床体线条（与 LogoMark.jsx 一致）
w = 34
draw.rounded_rectangle([136, 235, 376, 365], radius=26, outline=(255, 255, 255, 255), width=w)
draw.line([136, 328, 376, 328], fill=(255, 255, 255, 255), width=w)
draw.line([153, 350, 153, 404], fill=(255, 255, 255, 255), width=w)
draw.line([359, 350, 359, 404], fill=(255, 255, 255, 255), width=w)
# 枕头块
draw.rounded_rectangle([176, 238, 258, 286], radius=18, fill=(255, 255, 255, 255))

img.save(
    r"{out_ico}",
    format="ICO",
    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
"""
    subprocess.run([str(python_exe), "-c", code], check=True)
    if not out_ico.is_file():
        raise RuntimeError(f"未能生成图标文件: {out_ico}")
    return out_ico


def build_frontend_dist() -> None:
    """重新执行 `npm run build` 确保最新桌面端代码编译进 `官网/dist`。"""
    print("[1/6] 正在构建最新前端产物 (`npm run build`)...")
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd:
        raise RuntimeError("未找到 npm 命令，无法构建前端。")
    subprocess.run([npm_cmd, "run", "build"], cwd=str(SITE_DIR), check=True)
    desktop_html = SITE_DIST_DIR / "desktop.html"
    if not desktop_html.is_file():
        raise RuntimeError(f"前端构建完成后缺少 {desktop_html}")


def stage_desktop_static() -> None:
    """将桌面端所需的 HTML、图标及静态资源暂存到 backend/app/desktop_static/。"""
    print(f"[2/6] 正在整理桌面静态资源 -> {DESKTOP_STATIC_DIR}")
    if DESKTOP_STATIC_DIR.exists():
        shutil.rmtree(DESKTOP_STATIC_DIR)
    DESKTOP_STATIC_DIR.mkdir(parents=True, exist_ok=True)

    for single_name in ("desktop.html", "favicon.svg", "apple-touch-icon.png"):
        src = SITE_DIST_DIR / single_name
        if src.is_file():
            shutil.copy2(src, DESKTOP_STATIC_DIR / single_name)

    assets_src = SITE_DIST_DIR / "assets"
    if not assets_src.is_dir():
        raise RuntimeError(f"缺少前端资源目录: {assets_src}")
    shutil.copytree(assets_src, DESKTOP_STATIC_DIR / "assets")


def build_pyinstaller_bundle(python_exe: Path) -> Path:
    """调用 PyInstaller 以 --noconsole + 品牌图标打包生成独立桌面客户端。"""
    if not HOTELS_JSON.is_file():
        raise RuntimeError(f"缺少内置酒店种子数据: {HOTELS_JSON}")
    if not LAUNCHER_SCRIPT.is_file():
        raise RuntimeError(f"缺少桌面端启动入口: {LAUNCHER_SCRIPT}")

    if BUILD_ROOT.exists():
        shutil.rmtree(BUILD_ROOT)
    SPEC_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    icon_file = _generate_brand_ico(python_exe, ICON_PATH)

    cmd = [
        str(python_exe),
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--contents-directory",
        "_internal",
        "--noconsole",
        "--icon",
        str(icon_file),
        "--name",
        APP_NAME,
        "--specpath",
        str(SPEC_DIR),
        "--workpath",
        str(WORK_DIR),
        "--distpath",
        str(DIST_DIR),
        "--paths",
        str(BACKEND_DIR),
        "--add-data",
        f"{HOTELS_JSON};app/data",
        "--add-data",
        f"{DESKTOP_STATIC_DIR};app/desktop_static",
        "--collect-data",
        "webview",
        "--collect-binaries",
        "webview",
    ]
    for pkg in COLLECT_ALL_PACKAGES:
        cmd.extend(["--collect-all", pkg])
    for mod in HIDDEN_IMPORTS:
        cmd.extend(["--hidden-import", mod])
    for mod in EXCLUDED_MODULES:
        cmd.extend(["--exclude-module", mod])
    cmd.append(str(LAUNCHER_SCRIPT))

    print(f"[3/6] 正在使用 {python_exe} 执行 PyInstaller 无黑框独立窗口打包...")
    subprocess.run(cmd, cwd=str(ROOT_DIR), check=True)

    bundle_dir = DIST_DIR / APP_NAME
    exe_path = bundle_dir / f"{APP_NAME}.exe"
    if not exe_path.is_file():
        raise RuntimeError(f"PyInstaller 未生成预期可执行文件: {exe_path}")

    readme_path = bundle_dir / "使用说明.txt"
    readme_path.write_text(README_TEXT, encoding="utf-8-sig")

    forbidden = {".env", "llm_config.json", "hotelpick.db", "desktop.log"}
    leaked = [p for p in bundle_dir.rglob("*") if p.name in forbidden]
    if leaked:
        raise RuntimeError(f"打包目录中检测到敏感或临时文件，已中止: {leaked}")

    return bundle_dir


def _http_get(opener: urllib.request.OpenerDirector, url: str, timeout: float = 5.0) -> tuple[int, str]:
    with opener.open(url, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", errors="replace")
        return int(resp.status), body


def smoke_test_compiled_exe(bundle_dir: Path, port: int = 18779) -> dict:
    """真机双阶段冒烟测试：
    1) 接口与 SQLite 灌库验证（HOTELPICK_NO_BROWSER=1，验证 --noconsole 下 log_config=None 零报错）；
    2) 原生 WebView2 独立窗口拉起与自动关闭闭环验证（HOTELPICK_GUI_AUTOCLOSE_SEC=1.8）。
    """
    exe_path = bundle_dir / f"{APP_NAME}.exe"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    temp_data_dir = Path(tempfile.mkdtemp(prefix="hotelpick_exe_smoke_"))

    env = os.environ.copy()
    env["HOTELPICK_NO_BROWSER"] = "1"
    env["HOTELPICK_PORT"] = str(port)
    env["HOTELPICK_DATA_DIR"] = str(temp_data_dir)
    env.pop("DATABASE_URL", None)
    env.pop("APP_MODE", None)

    print(f"[4/6] 阶段 A：测试 --noconsole 编译产物后台服务与接口 ({exe_path})...")
    proc = subprocess.Popen([str(exe_path)], cwd=str(bundle_dir), env=env)

    base = f"http://127.0.0.1:{port}"
    try:
        health_ok = False
        deadline = time.monotonic() + 25.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                log_txt = (temp_data_dir / "desktop.log").read_text("utf-8", errors="replace") if (temp_data_dir / "desktop.log").is_file() else ""
                raise RuntimeError(f".exe 进程意外退出 (code={proc.returncode}):\n{log_txt}")
            try:
                code, text = _http_get(opener, f"{base}/api/health", timeout=1.5)
                if code == 200 and json.loads(text) == {"status": "ok"}:
                    health_ok = True
                    break
            except Exception:  # noqa: BLE001
                time.sleep(0.2)

        if not health_ok:
            raise RuntimeError("等待 .exe /api/health 就绪超时")

        root_code, root_html = _http_get(opener, f"{base}/")
        assert root_code == 200 and "酒店优选智能体" in root_html

        status_code, status_raw = _http_get(opener, f"{base}/api/desktop/status")
        status_json = json.loads(status_raw)
        assert status_code == 200
        assert status_json.get("hotel_count") == 75
        assert status_json.get("cities") == ["上海", "北京", "天津", "广州", "成都", "杭州"]

        quota_code, quota_raw = _http_get(opener, f"{base}/api/quota")
        assert quota_code == 200 and json.loads(quota_raw).get("enabled") is False
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)

    # 阶段 B：真实拉起原生 WebView2 窗口，待页面完全加载 (events.loaded) 后自动关闭，验证 DLL 完整性与退出码 0
    print("[4/6] 阶段 B：真机拉起原生 WebView2 独立桌面窗口并验证页面加载后自动关闭退出...")
    gui_env = os.environ.copy()
    gui_env.pop("HOTELPICK_NO_BROWSER", None)
    gui_env["HOTELPICK_GUI_AUTOCLOSE_SEC"] = "1.2"
    gui_env["HOTELPICK_PORT"] = str(port + 1)
    gui_env["HOTELPICK_DATA_DIR"] = str(temp_data_dir)
    try:
        gui_proc = subprocess.run([str(exe_path)], cwd=str(bundle_dir), env=gui_env, timeout=25)
    except subprocess.TimeoutExpired as exc:
        subprocess.run(["taskkill", "/F", "/IM", f"{APP_NAME}.exe"], capture_output=True)
        log_txt = (temp_data_dir / "desktop.log").read_text("utf-8", errors="replace") if (temp_data_dir / "desktop.log").is_file() else ""
        raise RuntimeError(f"原生 WebView2 窗口冒烟测试超时 (25s):\n{log_txt}") from exc
    if gui_proc.returncode != 0:
        log_txt = (temp_data_dir / "desktop.log").read_text("utf-8", errors="replace") if (temp_data_dir / "desktop.log").is_file() else ""
        raise RuntimeError(f"原生 WebView2 窗口冒烟测试失败 (code={gui_proc.returncode}):\n{log_txt}")

    shutil.rmtree(temp_data_dir, ignore_errors=True)
    assert not (bundle_dir / "data").exists(), "冒烟测试不应污染打包目录内的 data/"
    print("[4/6] 真机无黑框服务 + 原生 WebView2 独立窗口双阶段验证全部通过！")
    return {"ok": True}


def create_release_zip(bundle_dir: Path) -> Path:
    """将打包产物压缩为 POSIX 路径格式的 HotelPick-Desktop-Win64.zip，并同步到官网下载目录。"""
    PUBLIC_DOWNLOAD_ZIP.parent.mkdir(parents=True, exist_ok=True)
    if PUBLIC_DOWNLOAD_ZIP.exists():
        PUBLIC_DOWNLOAD_ZIP.unlink()

    print(f"[5/6] 正在生成 POSIX 压缩包 -> {PUBLIC_DOWNLOAD_ZIP}")
    files = sorted(p for p in bundle_dir.rglob("*") if p.is_file())
    with zipfile.ZipFile(
        PUBLIC_DOWNLOAD_ZIP,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=6,
    ) as zf:
        for file_path in files:
            rel_posix = file_path.relative_to(bundle_dir).as_posix()
            arcname = f"{ZIP_TOP_FOLDER}/{rel_posix}"
            zf.write(file_path, arcname=arcname)

    with zipfile.ZipFile(PUBLIC_DOWNLOAD_ZIP, mode="r") as zf:
        bad_file = zf.testzip()
        if bad_file is not None:
            raise RuntimeError(f"ZIP 完整性校验失败，损坏条目: {bad_file}")
        names = zf.namelist()
        assert any(n == f"{ZIP_TOP_FOLDER}/{APP_NAME}.exe" for n in names), "ZIP 缺少主程序 .exe"
        assert any(n == f"{ZIP_TOP_FOLDER}/使用说明.txt" for n in names), "ZIP 缺少 使用说明.txt"
        assert all("\\" not in n for n in names), "ZIP 中存在非 POSIX 反斜杠路径"

    if SITE_DIST_DIR.is_dir():
        DIST_DOWNLOAD_ZIP.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PUBLIC_DOWNLOAD_ZIP, DIST_DOWNLOAD_ZIP)
        print(f"[5/6] 已同步复制压缩包 -> {DIST_DOWNLOAD_ZIP}")

    return PUBLIC_DOWNLOAD_ZIP


def cleanup_temp_dirs() -> None:
    """清理构建期产生的临时目录，保持仓库整洁轻量。"""
    print("[6/6] 正在清理临时构建目录 (desktop_static 与 .build_desktop)...")
    for d in (DESKTOP_STATIC_DIR, BUILD_ROOT):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)


def main() -> None:
    python_exe = _resolve_pyinstaller_python()
    try:
        build_frontend_dist()
        stage_desktop_static()
        bundle_dir = build_pyinstaller_bundle(python_exe)
        smoke_test_compiled_exe(bundle_dir)
        zip_path = create_release_zip(bundle_dir)
    finally:
        cleanup_temp_dirs()

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    print(
        f"\n构建完成！\n"
        f"  产物路径: {zip_path}\n"
        f"  文件大小: {size_mb:.2f} MB ({zip_path.stat().st_size:,} bytes)"
    )


if __name__ == "__main__":
    main()
