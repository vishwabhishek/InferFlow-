#!/usr/bin/env python3
import os
import sys
import json
import time
import signal
import subprocess
from typing import Dict, Any

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".settings.json")
PID_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inferflow.pid")
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inferflow_daemon.log")

def load_settings() -> Dict[str, Any]:
    default_settings = {
        "fireworks_api_key": os.getenv("FIREWORKS_API_KEY", ""),
        "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
        "confidence_threshold": 0.50,
        "privacy_threshold": "warning",
        "cost_weight": 0.40,
        "latency_weight": 0.30,
        "quality_weight": 0.30,
        "local_model": "gemma4:e2b",
        "fireworks_model": "accounts/fireworks/models/glm-5p2",
        "openai_model": "gpt-4o-mini"
    }
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                saved = json.load(f)
                default_settings.update(saved)
        except Exception:
            pass
    return default_settings

def save_settings(settings: Dict[str, Any]):
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(settings, f, indent=2)
    except Exception as e:
        print(f"Error saving settings: {e}")

def is_process_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False

def daemon_start():
    if os.path.exists(PID_FILE):
        try:
            pid = int(open(PID_FILE).read().strip())
            if is_process_running(pid):
                print(f"InferFlow daemon is already running (PID: {pid}).")
                return
        except ValueError:
            pass

    print("Starting InferFlow daemon in background...")
    
    # Identify virtual environment binary path
    venv_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".venv")
    uvicorn_bin = os.path.join(venv_dir, "bin", "uvicorn")
    if not os.path.exists(uvicorn_bin):
        uvicorn_bin = "uvicorn"

    log_fd = open(LOG_FILE, "a")
    cmd = [uvicorn_bin, "main:app", "--host", "0.0.0.0", "--port", "8000"]
    
    try:
        p = subprocess.Popen(
            cmd,
            stdout=log_fd,
            stderr=log_fd,
            cwd=os.path.dirname(os.path.abspath(__file__)),
            preexec_fn=os.setpgrp
        )
        
        # Write PID
        with open(PID_FILE, "w") as f:
            f.write(str(p.pid))
            
        # Wait a moment and check if it stayed alive
        time.sleep(1.5)
        if p.poll() is not None:
            print(f"Failed to start daemon. Exit code: {p.returncode}. Check logs at: {LOG_FILE}")
            if os.path.exists(PID_FILE):
                os.remove(PID_FILE)
        else:
            print(f"InferFlow daemon started successfully (PID: {p.pid}).")
            print(f"Logs are being written to: {LOG_FILE}")
    except Exception as e:
        print(f"Error starting daemon: {e}")

def daemon_stop():
    if not os.path.exists(PID_FILE):
        print("InferFlow daemon is not running (no PID file found).")
        return

    try:
        pid = int(open(PID_FILE).read().strip())
        if not is_process_running(pid):
            print(f"Process with PID {pid} is not running. Cleaning up stale PID file.")
            os.remove(PID_FILE)
            return

        print(f"Stopping InferFlow daemon (PID: {pid})...")
        os.kill(pid, signal.SIGTERM)
        
        # Wait for shutdown
        for _ in range(5):
            if not is_process_running(pid):
                break
            time.sleep(1)
            
        if is_process_running(pid):
            print("Daemon did not stop gracefully. Sending SIGKILL...")
            os.kill(pid, signal.SIGKILL)
            
        print("InferFlow daemon stopped.")
    except Exception as e:
        print(f"Error stopping daemon: {e}")
    finally:
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)

def daemon_status():
    if os.path.exists(PID_FILE):
        try:
            pid = int(open(PID_FILE).read().strip())
            if is_process_running(pid):
                print(f"InferFlow daemon is RUNNING (PID: {pid}).")
                return
        except ValueError:
            pass
    print("InferFlow daemon is NOT RUNNING.")

def config_show():
    settings = load_settings()
    print("\n--- InferFlow Configuration Settings ---")
    for k, v in settings.items():
        # Mask sensitive keys for safety
        if "key" in k and v:
            masked = v[:6] + "..." + v[-4:] if len(v) > 10 else "******"
            print(f"  {k}: {masked}")
        else:
            print(f"  {k}: {v}")
    print("----------------------------------------\n")

def config_set(key: str, value: str):
    settings = load_settings()
    if key not in settings:
        print(f"Warning: '{key}' is not a standard configuration key. Setting it anyway.")
    
    # Handle type conversions
    if key in ["confidence_threshold", "cost_weight", "latency_weight", "quality_weight"]:
        try:
            settings[key] = float(value)
        except ValueError:
            print(f"Error: Value for '{key}' must be a float number.")
            sys.exit(1)
    else:
        settings[key] = value

    save_settings(settings)
    print(f"Configuration key '{key}' set to: {value}")

def model_set(model_type: str, model_name: str):
    settings = load_settings()
    model_type = model_type.lower()
    
    if model_type == "local":
        settings["local_model"] = model_name
        print(f"Local Ollama model set to: '{model_name}'")
    elif model_type in ["cloud", "fireworks"]:
        settings["fireworks_model"] = model_name
        print(f"Cloud Fireworks model set to: '{model_name}'")
    elif model_type == "openai":
        settings["openai_model"] = model_name
        print(f"Cloud OpenAI model set to: '{model_name}'")
    else:
        print(f"Error: Unknown model type '{model_type}'. Choose from: local, fireworks, openai.")
        sys.exit(1)

    save_settings(settings)

def print_help():
    print("""
InferFlow CLI Daemon Manager and Config Tool

Usage:
  inferflow daemon [start|stop|status]
  inferflow config [show|set] [key] [value]
  inferflow model set [local|fireworks|openai] [model_name]

Examples:
  inferflow daemon start
  inferflow daemon status
  inferflow config show
  inferflow config set confidence_threshold 0.65
  inferflow model set local gemma4:e2b
""")

def main():
    if len(sys.argv) < 2:
        print_help()
        sys.exit(0)

    category = sys.argv[1].lower()

    if category == "daemon":
        if len(sys.argv) < 3:
            print("Error: Missing daemon command (start/stop/status).")
            sys.exit(1)
        cmd = sys.argv[2].lower()
        if cmd == "start":
            daemon_start()
        elif cmd == "stop":
            daemon_stop()
        elif cmd == "status":
            daemon_status()
        else:
            print(f"Error: Unknown daemon command '{cmd}'. Use start, stop, or status.")
            sys.exit(1)

    elif category == "config":
        if len(sys.argv) < 3:
            print("Error: Missing config command (show/set).")
            sys.exit(1)
        cmd = sys.argv[2].lower()
        if cmd == "show":
            config_show()
        elif cmd == "set":
            if len(sys.argv) < 5:
                print("Error: Missing key or value. Usage: inferflow config set <key> <value>")
                sys.exit(1)
            config_set(sys.argv[3], sys.argv[4])
        else:
            print(f"Error: Unknown config command '{cmd}'. Use show or set.")
            sys.exit(1)

    elif category == "model":
        if len(sys.argv) < 5 or sys.argv[2].lower() != "set":
            print("Error: Invalid command. Usage: inferflow model set [local|fireworks|openai] [model_name]")
            sys.exit(1)
        model_set(sys.argv[3], sys.argv[4])

    else:
        print_help()
        sys.exit(1)

if __name__ == "__main__":
    main()
