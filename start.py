"""
start.py
Inicia o frontend (porta 3000) e o backend (porta 8000) simultaneamente.
"""

import os
import threading
import http.server
import socketserver
import subprocess
import sys

FRONTEND_DIR  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
BACKEND_DIR   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
FRONTEND_PORT = 3000


class FrontendHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=FRONTEND_DIR, **kwargs)

    def log_message(self, format, *args):
        pass  # silencia os logs de acesso do servidor estático


def run_frontend():
    with socketserver.TCPServer(("", FRONTEND_PORT), FrontendHandler) as httpd:
        print(f"[Frontend] Rodando em http://localhost:{FRONTEND_PORT}")
        httpd.serve_forever()


def run_backend():
    subprocess.run(
        [sys.executable, "main.py"],
        cwd=BACKEND_DIR,
    )


if __name__ == "__main__":
    frontend_thread = threading.Thread(target=run_frontend, daemon=True)
    frontend_thread.start()

    print("[Backend]  Iniciando em http://localhost:8000")
    run_backend()
