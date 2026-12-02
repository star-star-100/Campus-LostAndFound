import socket
import sys
from threading import Thread

import uvicorn

from app.main import app


class DesktopServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets)
        if self.started:
            print(f"CAMPUS_READY {sockets[0].getsockname()[1]}", flush=True)

    def quit_on_parent_exit(self):
        sys.stdin.buffer.read()
        self.should_exit = True


if __name__ == "__main__":
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        config = uvicorn.Config(app, loop="asyncio", http="h11", ws="none",
                                access_log=False, proxy_headers=False)
        server = DesktopServer(config)
        Thread(target=server.quit_on_parent_exit, daemon=True).start()
        server.run(sockets=[listener])
