"""
Server view - Server UI for hosting a game.
"""

import asyncio
import flet as ft
import websockets
from src.server import BuzzosaurusServer, get_local_ip
from app.routes import HOME
from app.views import show_leave_confirmation

HOST = "0.0.0.0"
PORT = 8766


class ServerState:
    """Mutable state for server view."""

    def __init__(self):
        self.server = BuzzosaurusServer()
        self.ws_server = None
        self.running = False


async def build_server_view(page: ft.Page, router):
    """Build and return the server view."""

    page.title = "Buzzosaurus - Server"
    page.vertical_alignment = ft.MainAxisAlignment.START

    state = ServerState()

    status_text = ft.Text("Server stopped", color=ft.Colors.GREY_700)
    players_text = ft.Text("Connected players: 0", size=16)
    start_button = ft.Button("Start server", width=220)
    stop_button = ft.Button("Stop server", width=220, disabled=True)
    quit_button = ft.Button("Back", width=80)
    reset_button = ft.Button("Reset round", width=220)

    podium_positions = []
    podium_steps = []
    for position, height, color in (
        (2, 100, ft.Colors.GREY_400),
        (1, 140, ft.Colors.AMBER_400),
        (3, 80, ft.Colors.BROWN_300),
    ):
        name_text = ft.Text("Waiting", size=16, weight=ft.FontWeight.BOLD)
        time_text = ft.Text("", size=14, color=ft.Colors.GREY_700)
        step = ft.Container(
            content=ft.Text(str(position), size=24, weight=ft.FontWeight.BOLD),
            height=height,
            bgcolor=ft.Colors.WHITE,
            border_radius=8,
            alignment=ft.Alignment(0, 0),
        )
        podium_positions.append((name_text, time_text, step, color))
        podium_steps.append(
            ft.Column(
                controls=[name_text, time_text, step],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.END,
                spacing=4,
                expand=1,
            )
        )
    podium_row = ft.Row(
        controls=podium_steps,
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.END,
        spacing=8,
        expand=True,
    )
    other_players = ft.Column(spacing=4)
    podium_panel = ft.Column(
        controls=[
            ft.Text("Podium", size=20, weight=ft.FontWeight.BOLD),
            podium_row,
            other_players,
        ],
        spacing=12,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
    )

    def update_podium():
        buzzes = state.server.buzzes
        first_ts = buzzes[0][1] if buzzes else None
        ranked_players = (
            [(name, round((timestamp - first_ts) * 1000)) for name, timestamp in buzzes]
            if first_ts is not None
            else []
        )

        for position, (name_text, time_text, step, color) in zip(
            (2, 1, 3), podium_positions
        ):
            index = position - 1
            if index < len(ranked_players):
                name, delay_ms = ranked_players[index]
                name_text.value = name
                time_text.value = f"+{delay_ms} ms"
                step.bgcolor = color
            else:
                name_text.value = "Waiting"
                time_text.value = ""
                step.bgcolor = ft.Colors.WHITE

        other_players.controls = (
            [
                ft.Text("Other players", weight=ft.FontWeight.BOLD),
                *(
                    ft.Text(f"{position}. {name}  +{delay_ms} ms")
                    for position, (name, delay_ms) in enumerate(
                        ranked_players[3:], start=4
                    )
                ),
            ]
            if len(ranked_players) > 3
            else []
        )

    async def update_status(message: str):
        status_text.value = message
        page.update()

    async def handle_server_change():
        names = list(state.server.players.values())
        players_text.value = f"Connected players: {len(names)}"
        if names:
            players_text.value += f" ({', '.join(names)})"
        update_podium()
        page.update()

    async def start_server(e):
        if state.running:
            return

        try:
            state.ws_server = await websockets.serve(state.server.handler, HOST, PORT)
            state.server.set_state_changed_callback(handle_server_change)
            state.running = True
            start_button.disabled = True
            stop_button.disabled = False
            await update_status(f"Server running on {get_local_ip()}:{PORT}")
        except Exception as ex:
            await update_status(f"Failed to start server: {ex}")

    async def stop_server(e):
        if not state.running:
            return

        state.running = False
        if state.ws_server is not None:
            state.ws_server.close()
            await state.ws_server.wait_closed()
            state.ws_server = None
        state.server.set_state_changed_callback(None)
        start_button.disabled = False
        stop_button.disabled = True
        await update_status("Server stopped")

    async def reset_round(e):
        await state.server.handle_reset()

    async def on_quit_click(e):
        async def leave_server():
            await stop_server(None)
            await router.navigate(HOME)

        show_leave_confirmation(page, leave_server)

    start_button.on_click = start_server
    stop_button.on_click = stop_server
    reset_button.on_click = reset_round
    quit_button.on_click = on_quit_click

    view = ft.SafeArea(
        content=ft.Column(
            controls=[
                ft.Text("Buzzosaurus Server", size=28, weight=ft.FontWeight.BOLD),
                status_text,
                ft.Row([start_button, stop_button, reset_button], wrap=True),
                players_text,
                podium_panel,
                quit_button,
            ],
            spacing=12,
            expand=True,
            scroll=ft.ScrollMode.AUTO,
        ),
        expand=True,
    )

    return view
