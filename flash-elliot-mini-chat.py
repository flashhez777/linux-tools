#!/usr/bin/env python3
"""FLASH Mini Chat — compact local desktop client for the OpenAI Responses API.

The key is stored in a per-user 0600 config file. Chat transcripts remain in
memory only. This is a separate API client, not a wrapper around chatgpt.com.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

APP_TITLE = "FLASH // MINI CHAT"
PROVIDERS = ("chatgpt", "deepseek", "gemini")
DEFAULT_MODELS = {"chatgpt": "", "deepseek": "deepseek-flash", "gemini": "gemini-3.8-flash"}
SECRET_SERVICE = "flash-elliot-mini-chat"
CHATGPT_SDK_DIR = Path.home() / ".local" / "share" / "flash-elliot-widgets" / "chatgpt-sdk"
CHATGPT_BRIDGE = Path.home() / ".local" / "lib" / "flash-elliot-widgets" / "flash-elliot-chatgpt-bridge.mjs"
APP_TITLE = "FLASH // MINI CHAT"
SYSTEM_INSTRUCTIONS = (
    "You are FLASH Mini Chat, a compact desktop assistant. Answer clearly and accurately. "
    "When discussing commands, explain risk and do not claim to have executed them. "
    "You cannot inspect the user's computer unless the user explicitly attaches a local telemetry snapshot. "
    "Never imply that this desktop client shares browser ChatGPT history, subscription entitlements, or tools."
)


def config_path() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "flash-elliot-widgets" / "mini-chat.json"


def secret_tool_lookup(account: str) -> str:
    if not account or not all(ch.isalnum() or ch in "-_" for ch in account):
        return ""
    executable = shutil.which("secret-tool")
    if not executable:
        return ""
    try:
        result = subprocess.run(
            [executable, "lookup", "service", SECRET_SERVICE, "account", account],
            capture_output=True, text=True, timeout=4, check=False,
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def secret_tool_store(account: str, secret: str) -> None:
    if not account or not all(ch.isalnum() or ch in "-_" for ch in account):
        raise ValueError("Invalid credential name")
    if not isinstance(secret, str) or not secret.strip() or len(secret) > 4096 or "\n" in secret or "\r" in secret:
        raise ValueError("Credential value is empty, too long, or contains a newline")
    executable = shutil.which("secret-tool")
    if not executable:
        raise RuntimeError("Install libsecret-tools and unlock a Linux desktop keyring first.")
    try:
        result = subprocess.run(
            [executable, "store", "--label=FLASH Mini Chat provider credential",
             "service", SECRET_SERVICE, "account", account],
            input=secret.strip(), capture_output=True, text=True, timeout=8, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("The Linux Secret Service keyring is unavailable or locked.") from exc
    if result.returncode != 0:
        raise RuntimeError("Could not save credentials to the Linux Secret Service keyring.")


def load_config() -> dict[str, Any]:
    defaults = {
        "provider": "chatgpt",
        "chatgpt_model": "",
        "deepseek_model": DEFAULT_MODELS["deepseek"],
        "gemini_model": DEFAULT_MODELS["gemini"],
        "google_project_id": "",
        "google_location": "us-central1",
        "max_output_tokens": 2048,
    }
    path = config_path()
    if path.is_symlink() or not path.is_file():
        return defaults
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            return defaults
        for key in ("provider", "chatgpt_model", "deepseek_model", "gemini_model", "google_project_id", "google_location"):
            if isinstance(value.get(key), str) and len(value[key]) <= 200:
                defaults[key] = value[key]
        if defaults["provider"] not in PROVIDERS:
            defaults["provider"] = "chatgpt"
        try:
            defaults["max_output_tokens"] = max(256, min(8192, int(value.get("max_output_tokens", 2048))))
        except (ValueError, TypeError):
            pass
        return defaults
    except (OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError):
        return defaults


def save_config(config: dict[str, Any]) -> None:
    provider = config.get("provider", "chatgpt")
    if provider not in PROVIDERS:
        raise ValueError("Unknown provider")
    payload = {
        "provider": provider,
        "chatgpt_model": str(config.get("chatgpt_model", ""))[:200],
        "deepseek_model": str(config.get("deepseek_model", DEFAULT_MODELS["deepseek"]))[:200],
        "gemini_model": str(config.get("gemini_model", DEFAULT_MODELS["gemini"]))[:200],
        "google_project_id": str(config.get("google_project_id", ""))[:200],
        "google_location": str(config.get("google_location", "us-central1"))[:100],
        "max_output_tokens": max(256, min(8192, int(config.get("max_output_tokens", 2048)))),
    }
    if payload["google_project_id"] and not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", payload["google_project_id"]):
        raise ValueError("Google Cloud project ID format is invalid.")
    if not re.fullmatch(r"[a-z0-9-]{1,60}", payload["google_location"]):
        raise ValueError("Google Cloud location format is invalid.")
    path = config_path()
    if path.is_symlink():
        raise ValueError("Refusing to overwrite a symlinked mini-chat configuration")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.parent.chmod(0o700)
    fd, temporary = tempfile.mkstemp(prefix=".mini-chat.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        path.chmod(0o600)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise

def socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        return Path(runtime) / "flash-elliot-mini-chat.sock"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "flash-elliot-widgets" / "mini-chat.sock"


def load_config() -> dict[str, Any]:
    path = config_path()
    if path.is_symlink() or not path.is_file():
        return {"api_key": "", "model": DEFAULT_MODEL, "max_output_tokens": 2048}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("configuration is not an object")
        key = value.get("api_key", "")
        model = value.get("model", DEFAULT_MODEL)
        tokens = value.get("max_output_tokens", 2048)
        return {
            "api_key": key if isinstance(key, str) else "",
            "model": model if isinstance(model, str) and 1 <= len(model) <= 100 else DEFAULT_MODEL,
            "max_output_tokens": max(256, min(8192, int(tokens))),
        }
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {"api_key": "", "model": DEFAULT_MODEL, "max_output_tokens": 2048}


def save_config(api_key: str, model: str, max_output_tokens: int = 2048) -> None:
    if not isinstance(api_key, str) or len(api_key) > 512 or "\n" in api_key or "\r" in api_key:
        raise ValueError("API key contains invalid characters or is too long")
    if not isinstance(model, str) or not model.strip() or len(model) > 100:
        raise ValueError("Model ID must be a non-empty string of at most 100 characters")
    path = config_path()
    if path.is_symlink():
        raise ValueError("Refusing to overwrite a symlinked API configuration")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.parent.chmod(0o700)
    payload = {
        "api_key": api_key.strip(),
        "model": model.strip(),
        "max_output_tokens": max(256, min(8192, int(max_output_tokens))),
    }
    fd, temporary = tempfile.mkstemp(prefix=".openai.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        path.chmod(0o600)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def clean_messages(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    clean = []
    for message in messages[-24:]:
        role, content = message.get("role"), message.get("content")
        if role in {"user", "assistant"} and isinstance(content, str):
            clean.append({"role": role, "content": content[:24000]})
    return clean


def _http_error(exc: urllib.error.HTTPError) -> str:
    try:
        body = json.loads(exc.read(8192).decode("utf-8", errors="replace"))
        error = body.get("error", {})
        if isinstance(error, dict):
            message = error.get("message", "The provider rejected the request.")
        elif isinstance(error, str):
            message = error
        else:
            message = "The provider rejected the request."
    except (OSError, ValueError, json.JSONDecodeError):
        message = "The provider rejected the request."
    return ("HTTP " + str(exc.code) + ": " + str(message))[:500]


def _consume_sse(request: urllib.request.Request, events: queue.Queue, cancel: threading.Event,
                 provider: str) -> None:
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            for raw in response:
                if cancel.is_set():
                    break
                line = raw.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    events.put(("done", ""))
                    return
                try:
                    event = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if provider == "deepseek":
                    error = event.get("error")
                    if error:
                        message = error.get("message", "DeepSeek API error") if isinstance(error, dict) else "DeepSeek API error"
                        events.put(("error", str(message)[:500]))
                        return
                    choices = event.get("choices", [])
                    if choices:
                        delta = choices[0].get("delta", {})
                        text_value = delta.get("content", "") if isinstance(delta, dict) else ""
                        if isinstance(text_value, str) and text_value:
                            events.put(("delta", text_value))
                else:
                    for candidate in event.get("candidates", []) if isinstance(event, dict) else []:
                        content = candidate.get("content", {})
                        for part in content.get("parts", []) if isinstance(content, dict) else []:
                            text_value = part.get("text", "") if isinstance(part, dict) else ""
                            if isinstance(text_value, str) and text_value:
                                events.put(("delta", text_value))
            if not cancel.is_set():
                events.put(("done", ""))
    except urllib.error.HTTPError as exc:
        events.put(("error", _http_error(exc)))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        events.put(("error", "Provider connection failed: " + type(exc).__name__ + ": " + str(exc)[:280]))
    except Exception as exc:
        events.put(("error", "Unexpected provider error: " + type(exc).__name__))


def _chatgpt_socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        return Path(runtime) / "flash-elliot-chatgpt.sock"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "flash-elliot-widgets" / "chatgpt.sock"


def ensure_chatgpt_bridge() -> Path:
    path = _chatgpt_socket_path()
    if path.is_symlink():
        raise RuntimeError("Refusing to use a symlinked ChatGPT bridge socket.")
    if path.exists() and not path.is_socket():
        path.unlink()
    if path.exists():
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(3.0)
                client.connect(str(path))
                client.sendall(b'{"action":"status"}\\n')
                response = client.makefile("r", encoding="utf-8").readline()
                event = json.loads(response)
                if event.get("type") in {"result", "error"}:
                    return path
        except (OSError, ValueError, json.JSONDecodeError):
            try:
                if path.is_socket() and not path.is_symlink():
                    path.unlink()
            except OSError:
                pass
    node = shutil.which("node")
    if not node or not CHATGPT_BRIDGE.is_file():
        raise RuntimeError("ChatGPT sign-in is not installed. Run the FLASH Widgets installer again with Node.js 22+ and Secret Service available.")
    try:
        version = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=2, check=False).stdout.strip()
        match = re.match(r"v(\d+)", version)
        if not match or int(match.group(1)) < 22:
            raise RuntimeError("ChatGPT sign-in bridge requires Node.js 22 or later.")
        subprocess.Popen(
            [node, str(CHATGPT_BRIDGE)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True,
        )
    except OSError as exc:
        raise RuntimeError("Could not start the ChatGPT sign-in bridge.") from exc
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if path.exists():
            return path
        time.sleep(0.1)
    raise RuntimeError("ChatGPT sign-in bridge did not create its local IPC socket. Check the user journal.")


def chatgpt_bridge_action(action: str, events: queue.Queue | None = None,
                          messages: list[dict[str, str]] | None = None, model: str = "",
                          cancel: threading.Event | None = None) -> dict[str, Any]:
    path = ensure_chatgpt_bridge()
    if cancel and cancel.is_set():
        return {"cancelled": True}
    request = {"action": action}
    if messages is not None:
        request["messages"] = clean_messages(messages)
    if model:
        request["model"] = model
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(610 if action == "signin" else 190)
        client.connect(str(path))
        client.sendall((json.dumps(request) + "\n").encode("utf-8"))
        reader = client.makefile("r", encoding="utf-8")
        result: dict[str, Any] = {}
        for line in reader:
            if cancel and cancel.is_set():
                try:
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as control:
                        control.settimeout(1)
                        control.connect(str(path))
                        control.sendall(b'{"action":"cancel"}\n')
                except OSError:
                    pass
                break
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = event.get("type")
            if kind == "delta" and events:
                events.put(("delta", event.get("delta", "")))
            elif kind == "status" and events:
                events.put(("status", event.get("message", "ChatGPT sign-in in progress")))
            elif kind == "error":
                raise RuntimeError(str(event.get("message", "ChatGPT request failed"))[:500])
            elif kind == "done":
                if events:
                    events.put(("done", ""))
                result = event
                break
            elif kind == "result":
                result = event
                break
        return result


def provider_ready(config: dict[str, Any]) -> tuple[bool, str]:
    provider = config.get("provider", "chatgpt")
    if provider == "chatgpt":
        try:
            state = chatgpt_bridge_action("status")
            session = state.get("session", {})
            if session.get("status") == "connected" and session.get("sharing"):
                return True, "ChatGPT account connected"
            if session.get("status") == "connected":
                return False, "Enable ChatGPT plan usage for this app in the browser consent/settings."
            return False, "Sign in with ChatGPT from Settings."
        except Exception as exc:
            return False, str(exc)
    if provider == "deepseek":
        deepseek_key = secret_tool_lookup("deepseek-api-key")
        return (bool(deepseek_key), "DeepSeek account API key connected" if deepseek_key else "Sign in at chat.deepseek.com, then create an API key in the DeepSeek Platform.")
    if provider == "gemini":
        if secret_tool_lookup("gemini-api-key"):
            return True, "Gemini API key connected"
        if config.get("google_project_id") and shutil.which("gcloud"):
            try:
                result = subprocess.run(["gcloud", "auth", "application-default", "print-access-token"],
                                        capture_output=True, text=True, timeout=8, check=False)
                if result.returncode == 0 and result.stdout.strip():
                    return True, "Google account connected through Application Default Credentials"
            except (OSError, subprocess.TimeoutExpired):
                pass
        return False, "Sign in with Google in Settings and set a Google Cloud project, or save a Gemini API key."
    return False, "Unknown provider"


def _stream_chatgpt(messages: list[dict[str, str]], config: dict[str, Any], events: queue.Queue,
                    cancel: threading.Event) -> None:
    try:
        model = config.get("chatgpt_model", "")
        if not model:
            models = chatgpt_bridge_action("models").get("models", [])
            if not models:
                raise RuntimeError("No ChatGPT models are available for this account.")
            model = models[0].get("slug", "")
            config["chatgpt_model"] = model
        chatgpt_bridge_action("send", events, messages, model, cancel)
    except Exception as exc:
        events.put(("error", str(exc)[:500]))


def stream_response(messages: list[dict[str, str]], config: dict[str, Any], events: queue.Queue,
                    cancel: threading.Event) -> None:
    provider = config.get("provider", "chatgpt")
    if provider == "chatgpt":
        _stream_chatgpt(messages, config, events, cancel)
        return
    clean = clean_messages(messages)
    if provider == "deepseek":
        key = secret_tool_lookup("deepseek-api-key")
        if not key:
            events.put(("error", "Connect your DeepSeek account in Settings and save its API key."))
            return
        model = config.get("deepseek_model", DEFAULT_MODELS["deepseek"])
        payload = {
            "model": model,
            "messages": [{"role": "system", "content": SYSTEM_INSTRUCTIONS}, *clean],
            "stream": True,
            "max_tokens": config.get("max_output_tokens", 2048),
        }
        request = urllib.request.Request(
            "https://api.deepseek.com/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                     "Accept": "text/event-stream", "User-Agent": "FLASH-Mini-Chat/3.0"},
            method="POST",
        )
        _consume_sse(request, events, cancel, "deepseek")
        return
    if provider == "gemini":
        model = config.get("gemini_model", DEFAULT_MODELS["gemini"])
        project = config.get("google_project_id", "")
        key = secret_tool_lookup("gemini-api-key")
        contents = [
            {"role": "model" if item["role"] == "assistant" else "user",
             "parts": [{"text": item["content"]}]}
            for item in clean
        ]
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTIONS}]},
            "contents": contents,
            "generationConfig": {"maxOutputTokens": config.get("max_output_tokens", 2048)},
        }
        if key:
            url = "https://generativelanguage.googleapis.com/v1beta/models/" + urllib.parse.quote(model, safe="-") + ":streamGenerateContent?alt=sse"
            headers = {"x-goog-api-key": key, "Content-Type": "application/json", "Accept": "text/event-stream"}
        else:
            if not project or not shutil.which("gcloud"):
                events.put(("error", "Connect a Google account with gcloud ADC and set its Cloud project, or save a Gemini API key."))
                return
            try:
                token = subprocess.run(
                    ["gcloud", "auth", "application-default", "print-access-token"],
                    capture_output=True, text=True, timeout=8, check=True,
                ).stdout.strip()
            except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
                events.put(("error", "Google ADC login is unavailable. Use Sign in with Google in Settings."))
                return
            location = config.get("google_location", "us-central1")
            host = "aiplatform.googleapis.com" if location == "global" else location + "-aiplatform.googleapis.com"
            url = "https://" + host + "/v1/projects/" + urllib.parse.quote(project, safe="-") + "/locations/" + urllib.parse.quote(location, safe="-") + "/publishers/google/models/" + urllib.parse.quote(model, safe="-") + ":streamGenerateContent?alt=sse"
            headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json", "Accept": "text/event-stream"}
        request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        _consume_sse(request, events, cancel, "gemini")
        return
    events.put(("error", "Unknown AI provider."))

def stop_chatgpt_bridge() -> bool:
    path = _chatgpt_socket_path()
    if path.is_symlink() or not path.exists() or not path.is_socket():
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(4.0)
            client.connect(str(path))
            client.sendall(b'{"action":"shutdown"}\n')
            response = client.makefile("r", encoding="utf-8").readline()
            event = json.loads(response)
            return event.get("type") == "result" and bool(event.get("shutdown"))
    except (OSError, ValueError, json.JSONDecodeError):
        return False


def local_snapshot() -> str:
    executable = Path.home() / ".local" / "bin" / "flash-elliot-widget-data.py"
    if not executable.is_file():
        return "Local telemetry collector is not installed."
    outputs = []
    for section in ("telemetry", "hardware", "kernel"):
        try:
            result = subprocess.run(
                [str(executable), section],
                capture_output=True, text=True, timeout=2, check=False,
            )
            if result.stdout.strip():
                outputs.append(f"[{section.upper()}]\n{result.stdout.strip()[:3000]}")
        except (OSError, subprocess.TimeoutExpired):
            outputs.append(f"[{section.upper()}] unavailable")
    return "\n\n".join(outputs)[:8000]


def send_command(path: Path, command: str) -> bool:
    try:
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.settimeout(1.0)
        client.connect(str(path))
        client.sendall(command.encode("ascii"))
        response = client.recv(32)
        client.close()
        return response.startswith(b"ok")
    except OSError:
        return False


def launch_app(start_minimized: bool = False) -> int:
    try:
        import tkinter as tk
        from tkinter import messagebox, ttk
    except ImportError:
        print("Tkinter is unavailable. Install the python3-tk package.", file=sys.stderr)
        return 2

    app_socket = socket_path()
    app_socket.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if app_socket.is_symlink():
        raise RuntimeError("Refusing to use a symlinked mini-chat control socket.")
    if app_socket.exists() and app_socket.is_socket():
        if send_command(app_socket, "ping"):
            if not start_minimized:
                send_command(app_socket, "toggle")
            return 0
        try:
            app_socket.unlink()
        except OSError:
            pass
    elif app_socket.exists():
        app_socket.unlink()

    root = tk.Tk()
    root.title(APP_TITLE)
    root.geometry("620x720")
    root.minsize(480, 520)
    root.configure(bg="#080d1b")
    root.attributes("-topmost", True)

    config = load_config()
    history: list[dict[str, str]] = []
    event_queue: queue.Queue = queue.Queue()
    pending_response: list[str] = []
    active_cancel: threading.Event | None = None
    worker_active = False
    socket_stop = threading.Event()
    server_socket: socket.socket | None = None
    account_status_labels: list[Any] = []

    def model_key(provider: str | None = None) -> str:
        return (provider or config.get("provider", "chatgpt")) + "_model"

    def active_model() -> str:
        return config.get(model_key(), DEFAULT_MODELS.get(config.get("provider", "chatgpt"), ""))

    def refresh_status(prefix: str = "READY") -> None:
        status.configure(text=prefix + "  •  " + config.get("provider", "chatgpt").upper() +
                         "  •  " + (active_model() or "MODEL AUTO") + "  •  CHAT LOCAL")

    header = tk.Frame(root, bg="#0d1728", padx=14, pady=10)
    header.pack(fill="x")
    tk.Label(header, text="F L A S H  //  M I N I  C H A T", bg="#0d1728", fg="#6ee7c9",
             font=("DejaVu Sans Mono", 11, "bold")).pack(anchor="w")
    status = tk.Label(header, text="AI PROVIDER  •  LOCAL CHAT HISTORY",
                      bg="#0d1728", fg="#7993a8", font=("DejaVu Sans Mono", 8))
    status.pack(anchor="w", pady=(3, 0))

    toolbar = tk.Frame(root, bg="#080d1b", padx=10, pady=8)
    toolbar.pack(fill="x")
    pin_var = tk.BooleanVar(value=True)
    context_var = tk.BooleanVar(value=False)
    provider_var = tk.StringVar(value=config.get("provider", "chatgpt"))

    def toggle_pin() -> None:
        root.attributes("-topmost", pin_var.get())

    def provider_changed(_event: Any = None) -> None:
        selected = provider_var.get().strip().lower()
        if selected in PROVIDERS:
            config["provider"] = selected
            try:
                save_config(config)
            except (OSError, ValueError):
                pass
            refresh_status("PROVIDER SELECTED")

    ttk.Style().configure("Flash.TButton", padding=(8, 4))
    tk.Checkbutton(toolbar, text="PIN WINDOW", variable=pin_var, command=toggle_pin,
                   bg="#080d1b", fg="#6ee7c9", selectcolor="#17263a",
                   activebackground="#080d1b", activeforeground="#6ee7c9",
                   font=("DejaVu Sans Mono", 8), borderwidth=0).pack(side="left")
    ttk.Label(toolbar, text="MODEL:").pack(side="left", padx=(12, 4))
    provider_combo = ttk.Combobox(toolbar, textvariable=provider_var, values=("chatgpt", "deepseek", "gemini"),
                                  state="readonly", width=10)
    provider_combo.pack(side="left")
    provider_combo.bind("<<ComboboxSelected>>", provider_changed)
    tk.Checkbutton(toolbar, text="ATTACH SYSTEM SNAPSHOT", variable=context_var,
                   bg="#080d1b", fg="#9bb3c5", selectcolor="#17263a",
                   activebackground="#080d1b", activeforeground="#6ee7c9",
                   font=("DejaVu Sans Mono", 8), borderwidth=0).pack(side="left", padx=8)

    def run_chatgpt_sign_in() -> None:
        def worker() -> None:
            try:
                result = chatgpt_bridge_action("signin", event_queue)
                models = chatgpt_bridge_action("models").get("models", [])
                event_queue.put(("account", {"session": result.get("session", {}),
                                             "models": models, "action": "signin"}))
            except Exception as exc:
                event_queue.put(("account_error", str(exc)[:500]))
        threading.Thread(target=worker, daemon=True).start()

    def run_chatgpt_disconnect() -> None:
        def worker() -> None:
            try:
                result = chatgpt_bridge_action("disconnect")
                session = result.get("session", {})
                event_queue.put(("account", {"session": session, "action": "disconnect"}))
            except Exception as exc:
                event_queue.put(("account_error", str(exc)[:500]))
        threading.Thread(target=worker, daemon=True).start()

    def run_chatgpt_model_refresh() -> None:
        def worker() -> None:
            try:
                result = chatgpt_bridge_action("models")
                event_queue.put(("account", {"session": result.get("session", {}),
                                             "models": result.get("models", []), "action": "models"}))
            except Exception as exc:
                event_queue.put(("account_error", str(exc)[:500]))
        threading.Thread(target=worker, daemon=True).start()

    def run_google_sign_in(project_id: str) -> None:
        def worker() -> None:
            gcloud = shutil.which("gcloud")
            if not gcloud:
                event_queue.put(("account_error", "Google Cloud CLI is not installed. Install google-cloud-cli, then sign in again."))
                return
            try:
                process = subprocess.Popen(
                    [gcloud, "auth", "application-default", "login"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                )
                output, _ = process.communicate(timeout=600)
                if process.returncode == 0:
                    if project_id:
                        subprocess.run([gcloud, "config", "set", "project", project_id],
                                       capture_output=True, text=True, timeout=15, check=False)
                    event_queue.put(("account", {"action": "google", "message": "Google Application Default Credentials connected."}))
                else:
                    event_queue.put(("account_error", (output or "Google sign-in did not complete.")[-500:]))
            except (OSError, subprocess.TimeoutExpired) as exc:
                event_queue.put(("account_error", "Google sign-in failed: " + type(exc).__name__))
        threading.Thread(target=worker, daemon=True).start()

    def settings_dialog() -> None:
        window = tk.Toplevel(root)
        window.title("FLASH AI Provider Connections")
        window.geometry("660x650")
        window.minsize(570, 560)
        window.configure(bg="#0d1728")
        window.transient(root)

        def label(parent: Any, title: str) -> None:
            tk.Label(parent, text=title, bg="#0d1728", fg="#6ee7c9",
                     font=("DejaVu Sans Mono", 9, "bold")).pack(anchor="w", padx=16, pady=(10, 4))

        tk.Label(window, text="PROVIDER AUTHENTICATION", bg="#0d1728", fg="#6ee7c9",
                 font=("DejaVu Sans Mono", 11, "bold")).pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(window, text="ChatGPT: browser OAuth. Gemini: Google Cloud OAuth or Gemini API key. "
                 "DeepSeek: account login plus API key. No website cookies are extracted.",
                 bg="#0d1728", fg="#9bb3c5", wraplength=620, justify="left",
                 font=("DejaVu Sans", 8)).pack(anchor="w", padx=16, pady=(0, 8))

        provider_settings = tk.Frame(window, bg="#0d1728")
        provider_settings.pack(fill="x", padx=16)
        model_vars = {
            "chatgpt": tk.StringVar(value=config.get("chatgpt_model", "")),
            "deepseek": tk.StringVar(value=config.get("deepseek_model", DEFAULT_MODELS["deepseek"])),
            "gemini": tk.StringVar(value=config.get("gemini_model", DEFAULT_MODELS["gemini"])),
        }
        project_var = tk.StringVar(value=config.get("google_project_id", ""))
        location_var = tk.StringVar(value=config.get("google_location", "us-central1"))
        deepseek_key_var = tk.StringVar()
        gemini_key_var = tk.StringVar()

        label(provider_settings, "CHATGPT MODEL ID (AVAILABLE AFTER ACCOUNT SIGN-IN)")
        ttk.Entry(provider_settings, textvariable=model_vars["chatgpt"]).pack(fill="x", padx=16)
        chatgpt_buttons = tk.Frame(provider_settings, bg="#0d1728")
        chatgpt_buttons.pack(fill="x", padx=16, pady=5)
        tk.Button(chatgpt_buttons, text="SIGN IN WITH CHATGPT", command=run_chatgpt_sign_in,
                  bg="#0f766e", fg="white", relief="flat", padx=12).pack(side="left")
        tk.Button(chatgpt_buttons, text="REFRESH MODELS", command=run_chatgpt_model_refresh,
                  bg="#17263a", fg="#d8e6f0", relief="flat", padx=10).pack(side="left", padx=8)
        tk.Button(chatgpt_buttons, text="DISCONNECT", command=run_chatgpt_disconnect,
                  bg="#17263a", fg="#d8e6f0", relief="flat", padx=10).pack(side="left", padx=8)
        tk.Button(chatgpt_buttons, text="USAGE / ACCESS", command=lambda: webbrowser.open("https://chatgpt.com/settings/usage"),
                  bg="#17263a", fg="#d8e6f0", relief="flat", padx=10).pack(side="left")

        label(provider_settings, "DEEPSEEK MODEL ID")
        ttk.Entry(provider_settings, textvariable=model_vars["deepseek"]).pack(fill="x", padx=16)
        label(provider_settings, "DEEPSEEK API KEY (GENERATED AFTER ACCOUNT LOGIN)")
        ttk.Entry(provider_settings, textvariable=deepseek_key_var, show="•").pack(fill="x", padx=16)
        tk.Label(provider_settings, text="DeepSeek currently documents Bearer API-key authentication, not third-party desktop OAuth. "
                 "The key is stored in the Linux keyring.",
                 bg="#0d1728", fg="#9bb3c5", wraplength=610, justify="left",
                 font=("DejaVu Sans", 8)).pack(anchor="w", padx=16, pady=4)
        deepseek_links = tk.Frame(provider_settings, bg="#0d1728")
        deepseek_links.pack(anchor="w", padx=16, pady=4)
        tk.Button(deepseek_links, text="OPEN DEEPSEEK CHAT LOGIN",
                  command=lambda: webbrowser.open("https://chat.deepseek.com"),
                  bg="#17263a", fg="#d8e6f0", relief="flat", padx=10).pack(side="left")
        tk.Button(deepseek_links, text="OPEN API KEY CONSOLE",
                  command=lambda: webbrowser.open("https://platform.deepseek.com/api_keys"),
                  bg="#17263a", fg="#d8e6f0", relief="flat", padx=10).pack(side="left", padx=6)

        label(provider_settings, "GEMINI MODEL ID")
        ttk.Entry(provider_settings, textvariable=model_vars["gemini"]).pack(fill="x", padx=16)
        label(provider_settings, "GEMINI API KEY (OPTIONAL FALLBACK)")
        ttk.Entry(provider_settings, textvariable=gemini_key_var, show="•").pack(fill="x", padx=16)
        project_row = tk.Frame(provider_settings, bg="#0d1728")
        project_row.pack(fill="x", padx=16, pady=4)
        tk.Label(project_row, text="GOOGLE CLOUD PROJECT", bg="#0d1728", fg="#9bb3c5",
                 font=("DejaVu Sans Mono", 8)).grid(row=0, column=0, sticky="w")
        ttk.Entry(project_row, textvariable=project_var, width=28).grid(row=1, column=0, sticky="ew", padx=(0, 8))
        tk.Label(project_row, text="LOCATION", bg="#0d1728", fg="#9bb3c5",
                 font=("DejaVu Sans Mono", 8)).grid(row=0, column=1, sticky="w")
        ttk.Entry(project_row, textvariable=location_var, width=18).grid(row=1, column=1, sticky="ew")
        project_row.columnconfigure(0, weight=1)
        tk.Button(provider_settings, text="SIGN IN WITH GOOGLE (GCloud ADC)",
                  command=lambda: run_google_sign_in(project_var.get().strip()),
                  bg="#0f766e", fg="white", relief="flat", padx=10).pack(anchor="w", padx=16, pady=5)
        tk.Label(provider_settings, text="Vertex AI requires a Google Cloud project with Vertex AI enabled and billing configured. "
                 "Alternatively, save a Gemini API key from AI Studio.",
                 bg="#0d1728", fg="#9bb3c5", wraplength=610, justify="left",
                 font=("DejaVu Sans", 8)).pack(anchor="w", padx=16, pady=4)
        tk.Button(provider_settings, text="OPEN GOOGLE AI STUDIO",
                  command=lambda: webbrowser.open("https://aistudio.google.com/app/apikey"),
                  bg="#17263a", fg="#d8e6f0", relief="flat", padx=10).pack(anchor="w", padx=16, pady=4)

        footer = tk.Frame(window, bg="#0d1728")
        footer.pack(fill="x", padx=16, pady=12)

        def save_settings() -> None:
            try:
                if deepseek_key_var.get().strip():
                    secret_tool_store("deepseek-api-key", deepseek_key_var.get().strip())
                if gemini_key_var.get().strip():
                    secret_tool_store("gemini-api-key", gemini_key_var.get().strip())
                config.update({
                    "provider": provider_var.get().strip().lower(),
                    "chatgpt_model": model_vars["chatgpt"].get().strip(),
                    "deepseek_model": model_vars["deepseek"].get().strip() or DEFAULT_MODELS["deepseek"],
                    "gemini_model": model_vars["gemini"].get().strip() or DEFAULT_MODELS["gemini"],
                    "google_project_id": project_var.get().strip(),
                    "google_location": location_var.get().strip() or "us-central1",
                })
                save_config(config)
                refresh_status("SETTINGS SAVED")
                window.destroy()
            except (OSError, ValueError, RuntimeError) as exc:
                messagebox.showerror("Settings not saved", str(exc), parent=window)

        tk.Button(footer, text="SAVE CONNECTION SETTINGS", command=save_settings,
                  bg="#0f766e", fg="white", activebackground="#115e59",
                  relief="flat", padx=14).pack(side="right")
        tk.Button(footer, text="CLOSE", command=window.destroy,
                  bg="#17263a", fg="#d8e6f0", relief="flat", padx=10).pack(side="right", padx=8)

        provider_var.set(config.get("provider", "chatgpt"))
        chatgpt_status = tk.Label(window, text="ChatGPT account status loads when sign-in starts.",
                                  bg="#0d1728", fg="#9bb3c5", font=("DejaVu Sans", 8))
        chatgpt_status.pack(anchor="w", padx=16, pady=(0, 8))
        account_status_labels.append(chatgpt_status)

        def refresh_provider_accounts() -> None:
            def worker() -> None:
                for name in PROVIDERS:
                    profile = dict(config)
                    profile["provider"] = name
                    ready, message = provider_ready(profile)
                    event_queue.put(("provider_status", f"{name.upper()}: {'CONNECTED' if ready else 'NOT CONNECTED'} — {message}"))
            threading.Thread(target=worker, daemon=True).start()

        refresh_provider_accounts()

    tk.Button(toolbar, text="PROVIDERS / LOGIN", command=settings_dialog,
              bg="#17263a", fg="#d8e6f0", activebackground="#22354d",
              relief="flat", padx=10).pack(side="right")
    refresh_status("READY")

    body = tk.Frame(root, bg="#080d1b", padx=12, pady=6)
    body.pack(fill="both", expand=True)
    transcript = tk.Text(body, wrap="word", state="disabled", bg="#080d1b", fg="#d8e6f0",
                         insertbackground="#6ee7c9", relief="flat", borderwidth=0,
                         font=("DejaVu Sans", 10), padx=6, pady=6, spacing1=3, spacing3=9)
    scroll = ttk.Scrollbar(body, orient="vertical", command=transcript.yview)
    transcript.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    transcript.pack(side="left", fill="both", expand=True)
    transcript.tag_configure("user", foreground="#6ee7c9", font=("DejaVu Sans", 10, "bold"))
    transcript.tag_configure("assistant", foreground="#e1eaf2", font=("DejaVu Sans", 10, "bold"))
    transcript.tag_configure("meta", foreground="#7890a6", font=("DejaVu Sans Mono", 8))
    transcript.tag_configure("error", foreground="#ff8d8d")
    transcript.tag_configure("body", foreground="#d8e6f0")

    def add_text(label: str, content: str, tag: str) -> None:
        transcript.configure(state="normal")
        transcript.insert("end", label + "\n", tag)
        transcript.insert("end", content + "\n\n", "body" if tag != "error" else "error")
        transcript.configure(state="disabled")
        transcript.see("end")

    add_text("FLASH MINI CHAT", "Choose ChatGPT, DeepSeek or Gemini. Open Providers / Login to connect an account. Press Ctrl+Alt+Space to toggle this window.", "meta")

    composer = tk.Frame(root, bg="#0d1728", padx=12, pady=10)
    composer.pack(fill="x")
    prompt = tk.Text(composer, height=4, wrap="word", bg="#111d30", fg="#e5edf5",
                     insertbackground="#6ee7c9", relief="flat", font=("DejaVu Sans", 10),
                     padx=9, pady=8)
    prompt.pack(fill="x", expand=True)

    buttons_row = tk.Frame(composer, bg="#0d1728")
    buttons_row.pack(fill="x", pady=(8, 0))
    foot = tk.Label(buttons_row, text="ENTER SENDS  •  SHIFT+ENTER NEW LINE  •  TRANSCRIPT NOT SAVED",
                    bg="#0d1728", fg="#6f8599", font=("DejaVu Sans Mono", 7))
    foot.pack(side="left")
    clear_button = tk.Button(buttons_row, text="NEW CHAT", bg="#17263a", fg="#d8e6f0",
                             relief="flat", padx=9, command=lambda: new_chat())
    clear_button.pack(side="right", padx=(6, 0))
    send_button = tk.Button(buttons_row, text="SEND  ↗", bg="#0f766e", fg="white",
                            activebackground="#115e59", relief="flat", padx=14)
    send_button.pack(side="right")

    def new_chat() -> None:
        if worker_active:
            return
        history.clear()
        transcript.configure(state="normal")
        transcript.delete("1.0", "end")
        transcript.configure(state="disabled")
        add_text("FLASH MINI CHAT", "New conversation. History is kept in memory only.", "meta")

    def finish_response() -> None:
        nonlocal worker_active, active_cancel
        worker_active = False
        active_cancel = None
        send_button.configure(state="normal", text="SEND  ↗")
        refresh_status("READY")
        if pending_response:
            answer = "".join(pending_response).strip()
            if answer:
                history.append({"role": "assistant", "content": answer})
            pending_response.clear()

    def send_message(event: Any = None) -> str | None:
        nonlocal worker_active, active_cancel
        if worker_active:
            return "break"
        text_value = prompt.get("1.0", "end-1c").strip()
        if not text_value:
            return "break"
        prompt.delete("1.0", "end")
        outgoing = text_value
        if context_var.get():
            outgoing += "\n\n[USER-REQUESTED LOCAL SYSTEM SNAPSHOT — read-only telemetry]\n" + local_snapshot()
        history.append({"role": "user", "content": outgoing})
        add_text("YOU", text_value, "user")
        if context_var.get():
            add_text("ATTACHED CONTEXT", "A local telemetry snapshot was included in this API request.", "meta")
        transcript.configure(state="normal")
        transcript.insert("end", "FLASH MINI CHAT\n", "assistant")
        transcript.configure(state="disabled")
        transcript.see("end")
        pending_response.clear()
        worker_active = True
        active_cancel = threading.Event()
        send_button.configure(state="disabled", text="SENDING…")
        status.configure(text=f"CONNECTING  •  {config.get('provider', 'chatgpt').upper()}  •  {active_model() or 'MODEL AUTO'}")
        request_messages = list(history)
        thread = threading.Thread(
            target=stream_response,
            args=(request_messages, dict(config), event_queue, active_cancel),
            daemon=True,
        )
        thread.start()
        return "break"

    def on_send_key(event: Any) -> str | None:
        if event.state & 0x0001:
            return None
        return send_message(event)

    send_button.configure(command=send_message)
    prompt.bind("<Return>", on_send_key)
    prompt.focus_set()

    def poll_events() -> None:
        nonlocal worker_active
        try:
            while True:
                kind, value = event_queue.get_nowait()
                if kind == "delta":
                    pending_response.append(value)
                    transcript.configure(state="normal")
                    transcript.insert("end", value, "body")
                    transcript.configure(state="disabled")
                    transcript.see("end")
                    status.configure(text=f"GENERATING  •  {config.get('provider', 'chatgpt').upper()}  •  {active_model() or 'MODEL AUTO'}")
                elif kind == "done":
                    transcript.configure(state="normal")
                    transcript.insert("end", "\n\n", "body")
                    transcript.configure(state="disabled")
                    finish_response()
                elif kind == "error":
                    add_text("API ERROR", value, "error")
                    finish_response()
                elif kind == "toggle":
                    if root.state() in {"withdrawn", "iconic"}:
                        root.deiconify()
                        root.lift()
                        prompt.focus_set()
                    else:
                        root.withdraw()
                elif kind == "status":
                    status.configure(text=str(value)[:100])
                elif kind == "account":
                    session = value.get("session", {}) if isinstance(value, dict) else {}
                    action = value.get("action", "") if isinstance(value, dict) else ""
                    if value.get("models") and not config.get("chatgpt_model"):
                        config["chatgpt_model"] = value["models"][0].get("slug", "")
                        try:
                            save_config(config)
                        except (OSError, ValueError):
                            pass
                    message = value.get("message", "") if isinstance(value, dict) else ""
                    if session:
                        message = "ChatGPT: " + str(session.get("status", "unknown"))
                        if session.get("sharing"):
                            message += " • plan usage authorized"
                        elif session.get("status") == "connected":
                            message += " • sharing permission not enabled"
                    add_text("ACCOUNT", message or (action.upper() + " completed."), "meta")
                    refresh_status("ACCOUNT UPDATED")
                elif kind == "provider_status":
                    for status_label in list(account_status_labels):
                        try:
                            if status_label.winfo_exists():
                                status_label.configure(text=str(value)[:500])
                        except Exception:
                            pass
                elif kind == "account_error":
                    add_text("ACCOUNT ERROR", value, "error")
                elif kind == "quit":
                    close_app()
        except queue.Empty:
            pass
        if root.winfo_exists():
            root.after(100, poll_events)

    def socket_server() -> None:
        nonlocal server_socket
        try:
            server_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server_socket.bind(str(app_socket))
            os.chmod(app_socket, 0o600)
            server_socket.listen(4)
            server_socket.settimeout(0.5)
            while not socket_stop.is_set():
                try:
                    client, _ = server_socket.accept()
                except socket.timeout:
                    continue
                with client:
                    command = client.recv(64).decode("ascii", errors="ignore")
                    if command == "toggle":
                        client.sendall(b"ok")
                        event_queue.put(("toggle", ""))
                    elif command == "quit":
                        client.sendall(b"ok")
                        event_queue.put(("quit", ""))
                    elif command == "ping":
                        client.sendall(b"ok")
        except OSError:
            pass

    server_thread = threading.Thread(target=socket_server, daemon=True)
    server_thread.start()

    def close_app() -> None:
        socket_stop.set()
        try:
            if server_socket:
                server_socket.close()
            app_socket.unlink(missing_ok=True)
        except OSError:
            pass
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_app)
    root.bind("<Escape>", lambda _event: root.withdraw())
    root.after(100, poll_events)
    if start_minimized:
        root.withdraw()
    root.mainloop()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH Mini Chat desktop client")
    parser.add_argument("--toggle", action="store_true", help="show/hide the running mini-chat window")
    parser.add_argument("--stop", action="store_true", help="close the running mini-chat window")
    parser.add_argument("--stop-bridge", action="store_true", help="stop the background ChatGPT sign-in bridge")
    parser.add_argument("--start-minimized", action="store_true", help="start hidden and wait for the desktop hotkey")
    args = parser.parse_args(argv)
    path = socket_path()
    if args.stop_bridge:
        stop_chatgpt_bridge()
        return 0
    if args.stop:
        send_command(path, "quit")
        return 0
    if args.toggle:
        if send_command(path, "toggle"):
            return 0
        return launch_app(start_minimized=False)
    if args.start_minimized and send_command(path, "ping"):
        return 0
    return launch_app(start_minimized=args.start_minimized)


if __name__ == "__main__":
    raise SystemExit(main())
