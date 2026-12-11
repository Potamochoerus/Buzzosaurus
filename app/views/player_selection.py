"""Player selection view - Choose a unique name and buzzer color."""

import json

import flet as ft
import websockets

from app.routes import PLAYER_LOGIN, PLAYER_PLAYING

BUZZER_COLORS = (
    ("Red", "#D32F2F"),
    ("Blue", "#1976D2"),
    ("Green", "#388E3C"),
    ("Purple", "#7B1FA2"),
    ("Orange", "#EF6C00"),
    ("Teal", "#00897B"),
)


async def build_player_selection_view(page: ft.Page, router, connection_data=None):
    """Build the player name and buzzer color selection view."""

    page.title = "Buzzosaurus - Player"

    ws = connection_data.get("ws") if connection_data else None
    if ws is None:
        await router.navigate(PLAYER_LOGIN)
        return ft.Column()

    name_field = ft.TextField(label="Player name", width=280, autofocus=True)
    status_text = ft.Text("", color=ft.Colors.RED_400)
    selected_color = {"value": BUZZER_COLORS[1][1]}
    color_buttons = []
    continue_button = ft.Button("Join game", width=280)
    back_button = ft.Button("Back", width=120)

    def update_color_buttons():
        for color_button, (_, color) in zip(color_buttons, BUZZER_COLORS):
            color_button.content.value = "✓" if color == selected_color["value"] else ""
        page.update()

    for label, color in BUZZER_COLORS:
        color_button = ft.Button(
            content=ft.Text(
                "✓" if color == selected_color["value"] else "",
                color=ft.Colors.WHITE,
            ),
            tooltip=label,
            width=44,
            height=44,
            style=ft.ButtonStyle(
                shape=ft.CircleBorder(),
                bgcolor={"": color, "disabled": color},
            ),
        )

        async def on_color_click(e, buzzer_color=color):
            selected_color["value"] = buzzer_color
            update_color_buttons()

        color_button.on_click = on_color_click
        color_buttons.append(color_button)

    async def on_join_click(e):
        name = name_field.value.strip() if name_field.value else ""
        if not name:
            status_text.value = "Please enter a player name"
            page.update()
            return

        status_text.value = "Checking player name..."
        continue_button.disabled = True
        page.update()

        try:
            await ws.send(
                json.dumps(
                    {
                        "type": "join",
                        "name": name,
                        "color": selected_color["value"],
                    }
                )
            )
            response = json.loads(await ws.recv())
            if response.get("type") != "join_result":
                status_text.value = "Unexpected response from the server"
            elif response.get("accepted"):
                await router.navigate(
                    PLAYER_PLAYING,
                    {
                        "ws": ws,
                        "player_name": name,
                        "color": selected_color["value"],
                    },
                )
                return
            elif response.get("reason") == "name_taken":
                status_text.value = "That player name is already taken"
            elif response.get("reason") == "invalid_name":
                status_text.value = "Please enter a valid player name"
            elif response.get("reason") == "invalid_color":
                status_text.value = "Please choose a valid buzzer color"
            else:
                status_text.value = "Unable to join the game"
        except websockets.exceptions.ConnectionClosed as ex:
            status_text.value = f"Failed to join game: {ex}"
        except json.JSONDecodeError as ex:
            status_text.value = f"Invalid response from server: {ex}"

        continue_button.disabled = False
        page.update()

    async def on_back_click(e):
        await ws.close()
        await router.navigate(PLAYER_LOGIN)

    continue_button.on_click = on_join_click
    back_button.on_click = on_back_click

    return ft.SafeArea(
        content=ft.Column(
            controls=[
                ft.Text("Choose your player", size=28, weight=ft.FontWeight.BOLD),
                name_field,
                ft.Text("Buzzer color"),
                ft.Row(
                    controls=color_buttons,
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=8,
                ),
                continue_button,
                status_text,
                back_button,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=15,
            expand=True,
        )
    )
