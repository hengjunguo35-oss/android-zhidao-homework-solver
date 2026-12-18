#!/usr/bin/env python3
"""Small, dependency-free ADB helper for driving an Android phone.

It talks to the locally running ADB server (default 127.0.0.1:5037), so it
does not need to know where adb.exe is installed.  It intentionally contains
no device serial, account, path, or network data.

Examples:
    python adb_ui.py devices
    python adb_ui.py --serial <serial> shot work/current.png
    python adb_ui.py tap 540 1000
    python adb_ui.py swipe 540 1500 540 700 500
    python adb_ui.py ui
    python adb_ui.py shell "dumpsys window"
"""
from __future__ import annotations

import argparse
import os
import shlex
import socket
import sys
import time
import xml.etree.ElementTree as ET
from typing import NamedTuple

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


class AdbError(RuntimeError):
    pass


class Device(NamedTuple):
    serial: str
    state: str


class Adb:
    def __init__(
        self,
        serial: str | None = None,
        host: str = "127.0.0.1",
        port: int = 5037,
        timeout: float = 30.0,
    ) -> None:
        self.serial = serial or os.environ.get("ANDROID_SERIAL") or None
        self.host = host
        self.port = port
        self.timeout = timeout
        self._resolved_serial: str | None = None

    # ---------- ADB protocol ----------

    def _connect(self) -> socket.socket:
        try:
            sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        except OSError as exc:
            raise AdbError(
                f"无法连接本机 ADB 服务 {self.host}:{self.port}。"
                "请先运行 `adb start-server`，确认 USB 调试已开启并允许本机调试。"
            ) from exc
        sock.settimeout(self.timeout)
        return sock

    @staticmethod
    def _packet(payload: bytes | str) -> bytes:
        data = payload.encode("utf-8") if isinstance(payload, str) else payload
        return f"{len(data):04x}".encode("ascii") + data

    @staticmethod
    def _read_exact(sock: socket.socket, size: int) -> bytes:
        buf = bytearray()
        while len(buf) < size:
            chunk = sock.recv(size - len(buf))
            if not chunk:
                break
            buf.extend(chunk)
        return bytes(buf)

    def _read_status(self, sock: socket.socket) -> bytes:
        return self._read_exact(sock, 4)

    def _read_error(self, sock: socket.socket) -> str:
        raw = self._read_exact(sock, 4)
        if len(raw) != 4:
            return raw.decode("utf-8", errors="replace")
        try:
            length = int(raw, 16)
        except ValueError:
            return raw.decode("utf-8", errors="replace")
        return self._read_exact(sock, length).decode("utf-8", errors="replace")

    def devices(self) -> list[Device]:
        """Return all devices reported by the ADB server."""
        sock = self._connect()
        try:
            sock.sendall(self._packet("host:devices"))
            status = self._read_status(sock)
            if status != b"OKAY":
                raise AdbError("ADB host:devices 失败: " + self._read_error(sock))
            raw_len = self._read_exact(sock, 4)
            if len(raw_len) != 4:
                raise AdbError("ADB host:devices 返回的长度不完整")
            length = int(raw_len, 16)
            payload = self._read_exact(sock, length)
        finally:
            sock.close()

        devices: list[Device] = []
        for line in payload.decode("utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) == 1:
                parts = line.split()
            if len(parts) >= 2:
                devices.append(Device(parts[0], " ".join(parts[1:]).strip()))
        return devices

    def resolve_serial(self) -> str:
        if self.serial:
            return self.serial
        devices = self.devices()
        ready = [device for device in devices if device.state == "device"]
        if len(ready) == 1:
            return ready[0].serial
        if not devices:
            raise AdbError(
                "未发现安卓设备。请检查数据线、USB 调试开关和手机上的“允许 USB 调试”提示。"
            )
        if not ready:
            raise AdbError(
                "设备已连接但未授权。请解锁手机并在弹窗中点击“允许 USB 调试”。"
            )
        listing = "; ".join(f"{device.serial} ({device.state})" for device in ready)
        raise AdbError(
            "检测到多台可用设备。请设置环境变量 ANDROID_SERIAL，或传入 --serial。"
            " 当前设备: " + listing
        )

    def _transport(self, sock: socket.socket, serial: str) -> None:
        sock.sendall(self._packet("host:transport:" + serial))
        status = self._read_status(sock)
        if status != b"OKAY":
            raise AdbError("ADB transport 失败: " + self._read_error(sock))

    def command(self, service: str, timeout: float | None = None) -> bytes:
        """Run one ADB service command and return its raw output."""
        serial = self._resolved_serial or self.resolve_serial()
        self._resolved_serial = serial
        sock = self._connect()
        try:
            self._transport(sock, serial)
            sock.sendall(self._packet(service))
            status = self._read_status(sock)
            if status != b"OKAY":
                raise AdbError("ADB service 失败: " + self._read_error(sock))
            if timeout is not None:
                sock.settimeout(timeout)
            chunks: list[bytes] = []
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
            return b"".join(chunks)
        finally:
            sock.close()

    def shell(self, command: str, timeout: float | None = None) -> str:
        return self.command("shell:" + command, timeout=timeout).decode(
            "utf-8", errors="replace"
        )

    # ---------- Device operations ----------

    def screenshot(self) -> bytes:
        # Prefer exec-out (no CRLF translation).  Some ADB servers reject it;
        # fall back to shell:screencap and repair the usual CRLF translation.
        try:
            data = self.command("exec-out:screencap -p")
            if data.startswith(b"\x89PNG"):
                return data
        except AdbError:
            pass
        data = self.command("shell:screencap -p")
        if data.startswith(b"\x89PNG"):
            return data
        data = data.replace(b"\r\n", b"\n")
        if not data.startswith(b"\x89PNG"):
            raise AdbError("截图没有返回 PNG 数据；请确认手机屏幕已解锁。")
        return data

    def dump_ui(self) -> str:
        self.shell("uiautomator dump /sdcard/window.xml", timeout=45)
        return self.shell("cat /sdcard/window.xml", timeout=30)

    def start_app(self, package: str) -> str:
        return self.shell(
            "monkey -p " + shlex.quote(package) + " -c android.intent.category.LAUNCHER 1",
            timeout=30,
        )


def summarize_xml(xml_text: str) -> str:
    text = xml_text.strip()
    start = text.find("<?xml")
    if start > 0:
        text = text[start:]
    root = ET.fromstring(text)
    lines: list[str] = []
    for node in root.iter("node"):
        attrs = node.attrib
        label = attrs.get("text") or attrs.get("content-desc") or ""
        cls = attrs.get("class", "").split(".")[-1]
        clickable = attrs.get("clickable") == "true"
        bounds = attrs.get("bounds", "")
        if not label and not clickable:
            continue
        flags: list[str] = []
        if clickable:
            flags.append("click")
        if attrs.get("checkable") == "true":
            flags.append("checkable")
        if attrs.get("checked") == "true":
            flags.append("CHECKED")
        if attrs.get("enabled") == "false":
            flags.append("disabled")
        if attrs.get("focused") == "true":
            flags.append("focused")
        if attrs.get("scrollable") == "true":
            flags.append("scroll")
        suffix = f"[{','.join(flags)}]" if flags else ""
        lines.append(f"{cls}{suffix} {bounds} {label!r}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="通过本机 ADB 服务操控一台安卓手机（无第三方依赖）。"
    )
    parser.add_argument("--serial", default=None, help="设备序列号；默认使用 ANDROID_SERIAL 或自动选择唯一设备")
    parser.add_argument("--host", default="127.0.0.1", help="ADB 服务地址，默认 127.0.0.1")
    parser.add_argument("--port", type=int, default=5037, help="ADB 服务端口，默认 5037")
    parser.add_argument("--timeout", type=float, default=30.0, help="单次连接/读取的超时秒数")
    sub = parser.add_subparsers(dest="action", required=True)

    sub.add_parser("devices", help="列出 ADB 设备及状态")

    p_shell = sub.add_parser("shell", help="执行一条 adb shell 命令")
    p_shell.add_argument("command", nargs="+", help="shell 命令；复杂命令请整体加引号")

    p_shot = sub.add_parser("shot", help="截图到 PNG 文件")
    p_shot.add_argument("path", nargs="?", default="zhidao-screen.png", help="输出 PNG 路径")

    p_ui = sub.add_parser("ui", help="导出精简的 UI 无障碍树")
    p_ui.add_argument("--raw", action="store_true", help="输出原始 XML")

    p_tap = sub.add_parser("tap", help="点击屏幕坐标")
    p_tap.add_argument("x", type=int)
    p_tap.add_argument("y", type=int)

    p_swipe = sub.add_parser("swipe", help="滑动：x1 y1 x2 y2 [毫秒]")
    p_swipe.add_argument("coords", nargs="+", type=int)

    sub.add_parser("back", help="按返回键")
    sub.add_parser("home", help="按 Home 键")

    p_key = sub.add_parser("key", help="发送 Android keycode")
    p_key.add_argument("keycode")

    p_text = sub.add_parser("text", help="输入 ASCII 文本（中文请用其他输入方案）")
    p_text.add_argument("text", nargs="+")

    p_start = sub.add_parser("startapp", help="用 monkey 启动应用")
    p_start.add_argument("package")

    sub.add_parser("focus", help="显示前台 Activity 与窗口")

    p_wait = sub.add_parser("wait", help="等待指定秒数")
    p_wait.add_argument("seconds", type=float)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    adb = Adb(serial=args.serial, host=args.host, port=args.port, timeout=args.timeout)

    try:
        if args.action == "devices":
            devices = adb.devices()
            if not devices:
                print("NO_DEVICES")
            for device in devices:
                print(f"{device.serial}\t{device.state}")
            return 0

        if args.action == "shell":
            print(adb.shell(" ".join(args.command)))
            return 0

        if args.action == "shot":
            data = adb.screenshot()
            out = os.path.abspath(os.path.expanduser(args.path))
            parent = os.path.dirname(out)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(out, "wb") as handle:
                handle.write(data)
            print(f"{out}\t{len(data)} bytes")
            return 0

        if args.action == "ui":
            raw = adb.dump_ui()
            if args.raw:
                print(raw)
            else:
                try:
                    print(summarize_xml(raw))
                except Exception as exc:  # keep the command useful on odd dumps
                    print(raw)
                    print("parse-error:", exc)
            return 0

        if args.action == "tap":
            print(adb.shell(f"input tap {args.x} {args.y}"))
            return 0

        if args.action == "swipe":
            if len(args.coords) not in (4, 5):
                parser.error("swipe 需要 4 或 5 个数字：x1 y1 x2 y2 [毫秒]")
            duration = args.coords[4] if len(args.coords) == 5 else 500
            print(
                adb.shell(
                    f"input swipe {args.coords[0]} {args.coords[1]} "
                    f"{args.coords[2]} {args.coords[3]} {duration}"
                )
            )
            return 0

        if args.action == "back":
            print(adb.shell("input keyevent 4"))
            return 0

        if args.action == "home":
            print(adb.shell("input keyevent 3"))
            return 0

        if args.action == "key":
            print(adb.shell("input keyevent " + shlex.quote(args.keycode)))
            return 0

        if args.action == "text":
            text = " ".join(args.text)
            if any(ord(ch) > 127 for ch in text):
                print(
                    "警告: input text 对非 ASCII 字符不可靠；中文请使用 ADB Keyboard 等输入方案。",
                    file=sys.stderr,
                )
            print(adb.shell("input text " + shlex.quote(text)))
            return 0

        if args.action == "startapp":
            print(adb.start_app(args.package))
            return 0

        if args.action == "focus":
            print(
                adb.shell(
                    'dumpsys activity activities | grep -E "mResumedActivity|mFocusedApp"'
                )
            )
            print(
                adb.shell('dumpsys window | grep -E "mCurrentFocus|mFocusedApp"')
            )
            return 0

        if args.action == "wait":
            time.sleep(args.seconds)
            return 0

    except AdbError as exc:
        print(f"ADB_ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
