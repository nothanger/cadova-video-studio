"""Desktop entrypoint. Open the browser only after Uvicorn has bound the port."""

import asyncio
import webbrowser

import uvicorn


class Desktop(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets)
        if self.started:
            webbrowser.open("http://127.0.0.1:8765")


if __name__ == "__main__":
    asyncio.run(Desktop(uvicorn.Config("app:app", host="127.0.0.1", port=8765)).serve())
