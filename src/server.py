"""
Buzzosaurus - Server
--------------------

Minimal WebSocket server for a local-network buzzer app.

The server is the single source of truth for timing: it timestamps every
"buzz" the instant it receives it, so players' phone clocks (which may be
slightly out of sync) never matter.

Run:
    python server.py
"""

import asyncio
import contextlib
import json
import re
import time

import websockets
import socket
from websockets.asyncio.server import ServerConnection

HOST = "0.0.0.0"
PORT = 8766
DEFAULT_PLAYER_COLOR = "#1976D2"


class BuzzosaurusServer:
    """Holds all the game state and the logic to update it."""

    def __init__(self):
        # websocket -> player name
        self.players: dict[ServerConnection, str] = {}
        self.player_colors: dict[ServerConnection, str] = {}
        # ordered list of (name, timestamp) for the current round
        self.buzzes: list[tuple[str, float]] = []
        self.buzz_colors: dict[str, str] = {}
        self._state_changed_callback = None

    def set_state_changed_callback(self, callback) -> None:
        self._state_changed_callback = callback

    async def _notify_state_changed(self) -> None:
        if self._state_changed_callback is None:
            return
        result = self._state_changed_callback()
        if asyncio.iscoroutine(result):
            await result

    @property
    def locked(self) -> bool:
        """True once someone has buzzed this round."""
        return len(self.buzzes) > 0

    async def broadcast(self, message: dict) -> None:
        if not self.players:
            return
        data = json.dumps(message)
        await asyncio.gather(
            *(ws.send(data) for ws in list(self.players.keys())),
            return_exceptions=True,
        )

    async def send_player_list(self) -> None:
        await self.broadcast(
            {
                "type": "player_list",
                "players": list(self.players.values()),
            }
        )
        print(f"Connected players: {', '.join(list(self.players.values()))}")

    async def handle_join(
        self, ws: ServerConnection, name: str, color: str | None = None
    ) -> None:
        normalized_name = name.strip() if isinstance(name, str) else ""
        if not normalized_name:
            await ws.send(
                json.dumps(
                    {"type": "join_result", "accepted": False, "reason": "invalid_name"}
                )
            )
            return

        if color is not None and (
            not isinstance(color, str)
            or re.fullmatch(r"#[0-9A-Fa-f]{6}", color) is None
        ):
            await ws.send(
                json.dumps(
                    {
                        "type": "join_result",
                        "accepted": False,
                        "reason": "invalid_color",
                    }
                )
            )
            return

        if ws in self.players:
            await ws.send(
                json.dumps(
                    {
                        "type": "join_result",
                        "accepted": False,
                        "reason": "already_joined",
                    }
                )
            )
            return

        if any(
            player_name.casefold() == normalized_name.casefold()
            for player_name in self.players.values()
        ):
            await ws.send(
                json.dumps(
                    {"type": "join_result", "accepted": False, "reason": "name_taken"}
                )
            )
            return

        self.players[ws] = normalized_name
        self.player_colors[ws] = color or DEFAULT_PLAYER_COLOR
        await ws.send(json.dumps({"type": "join_result", "accepted": True}))
        await self.send_player_list()
        await self._notify_state_changed()

    async def handle_buzz(self, ws: ServerConnection) -> None:
        name = self.players.get(ws)
        if name is None:
            return

        if any(existing_name == name for existing_name, _ in self.buzzes):
            return  # this player already buzzed this round, ignore

        # Timepoint for this buzz
        now = time.monotonic()

        # Add to the buzz stack
        self.buzzes.append((name, now))
        self.buzz_colors[name] = self.player_colors.get(ws, DEFAULT_PLAYER_COLOR)

        # First player buzz timepoint
        first_ts = self.buzzes[0][1]

        # Rank all buzz
        ranking = [
            {"name": n, "delta_ms": round((ts - first_ts) * 1000)}
            for n, ts in self.buzzes
        ]

        await self._notify_state_changed()

        await self.broadcast(
            {
                "type": "buzz_result",
                "winner": self.buzzes[0][0],
                "ranking": ranking,
                "current_buzz": {
                    "name": name,
                    "delta_ms": round((now - first_ts) * 1000),
                },
            }
        )

    async def handle_reset(self) -> None:
        self.buzzes.clear()
        self.buzz_colors.clear()
        await self.broadcast({"type": "reset"})
        await self._notify_state_changed()

    async def handler(self, ws: ServerConnection) -> None:
        try:
            async for raw in ws:
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                msg_type = msg.get("type")
                if msg_type == "join":
                    await self.handle_join(
                        ws, msg.get("name", "Anonyme"), msg.get("color")
                    )
                elif msg_type == "buzz":
                    await self.handle_buzz(ws)
        finally:
            self.players.pop(ws, None)
            self.player_colors.pop(ws, None)
            await self.send_player_list()
            await self._notify_state_changed()


async def admin_console(server: BuzzosaurusServer) -> None:
    """Type 'r' + Enter in the terminal running the server to reset a round."""
    loop = asyncio.get_event_loop()
    while True:
        try:
            line = await loop.run_in_executor(None, input)
        except EOFError:
            await asyncio.Event().wait()
            return
        if line.strip().lower() == "r":
            await server.handle_reset()
            print("-> Round reset")


def get_local_ip() -> str:
    """Best-effort way to find this machine's LAN IP address."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


async def main() -> None:
    server = BuzzosaurusServer()

    async with websockets.serve(server.handler, HOST, PORT):
        print(f"Buzzosaurus server listening on {HOST}:{PORT}")
        print("Type 'r' + Enter to reset a round.")
        await admin_console(server)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
