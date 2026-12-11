"""
Player login view - Connection setup for joining a game.
"""

import json
import flet as ft
import websockets
from app.routes import HOME, PLAYER_SELECTION


class PlayerLoginState:
    """State for the login view."""

    def __init__(self):
        self.ws: websockets.ClientConnection | None = None
        self.server_ip = ""
        self.server_port = ""


async def build_player_login_view(page: ft.Page, router):
    """Build and return the player login view."""

    page.title = "Buzzosaurus - Join Game"

    state = PlayerLoginState()

    ip_field = ft.TextField(
        label="Server IP (ex: 192.168.1.181)", value="192.168.1.181", width=280
    )
    port_field = ft.TextField(label="Port", value="8766", width=280)
    status_text = ft.Text("", color=ft.Colors.RED_400)
    connect_button = ft.Button("Log in", width=280)
    back_button = ft.Button("Back", width=120)

    view = ft.SafeArea(
        content=ft.Column(
            controls=[
                ft.Text("Buzzosaurus", size=32, weight=ft.FontWeight.BOLD),
                ip_field,
                port_field,
                connect_button,
                status_text,
                back_button,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=15,
            expand=True,
        )
    )

    async def on_connect_click(e):
        ip = ip_field.value.strip() if ip_field.value else ""
        port = (port_field.value or "8766").strip()

        if not ip:
            status_text.value = "Please fill the host server IP"
            page.update()
            return

        status_text.value = "Connection ..."
        connect_button.disabled = True
        page.update()

        try:
            state.ws = await websockets.connect(f"ws://{ip}:{port}")
            state.server_ip = ip
            state.server_port = port
        except Exception as ex:
            status_text.value = f"Failed to connect : {ex}"
            connect_button.disabled = False
            page.update()
            return

        await router.navigate(PLAYER_SELECTION, {"ws": state.ws})

    async def on_back_click(e):
        await router.navigate(HOME)

    connect_button.on_click = on_connect_click
    back_button.on_click = on_back_click

    return view
