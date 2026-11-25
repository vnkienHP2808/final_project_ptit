"""Keep the private RAG bridge alive while this Windows machine is running."""

import argparse
import os
import subprocess
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="54.206.62.8")
    parser.add_argument("--key", type=Path, default=Path.home() / ".ssh/chatbot_ec2_tunnel_20261025")
    args = parser.parse_args()
    if not args.key.is_file():
        raise SystemExit("Tunnel key is missing; deploy the restricted bridge key first")
    run_dir = Path(__file__).resolve().parents[1] / "test_ui/.run"
    run_dir.mkdir(parents=True, exist_ok=True)
    lock = (run_dir / "ec2-tunnel.lock").open("a+b")
    if os.name == "nt":
        import msvcrt

        lock.seek(0)
        if lock.read(1) == b"":
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise SystemExit("A tunnel supervisor is already running") from None
    command = [
        "ssh",
        "-N",
        "-T",
        "-i",
        str(args.key),
        "-o",
        "BatchMode=yes",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "ConnectTimeout=10",
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "ServerAliveInterval=20",
        "-o",
        "ServerAliveCountMax=3",
        "-R",
        "127.0.0.1:18000:127.0.0.1:8000",
        f"chatbot-tunnel@{args.host}",
    ]
    delay = 5
    try:
        while True:
            started = time.monotonic()
            print(time.strftime("%Y-%m-%d %H:%M:%S"), "Connecting private RAG bridge", flush=True)
            child = subprocess.Popen(command)
            (run_dir / "ec2-tunnel-ssh.pid").write_text(str(child.pid))
            try:
                code = child.wait()
            finally:
                if child.poll() is None:
                    child.terminate()
                    child.wait(timeout=10)
            delay = 5 if time.monotonic() - started > 120 else min(delay * 2, 60)
            print(f"SSH exited with code {code}; reconnecting in {delay}s", flush=True)
            time.sleep(delay)
    except KeyboardInterrupt:
        print("Bridge stopped", flush=True)
    finally:
        lock.close()


if __name__ == "__main__":
    main()
