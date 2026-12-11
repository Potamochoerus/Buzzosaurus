import asyncio
import contextlib
import json

import flet as ft
import pytest

from app.views import player_login, player_playing, home, server
from app.router import Router
from app import routes


class FakePage:
    def __init__(self):
        self.controls = []
        self.title = None
        self.vertical_alignment = None
        self.horizontal_alignment = None
        self.padding = None
        self.updated = False
        self.tasks = []
        self.dialogs = []

    def add(self, *controls):
        self.controls.extend(controls)

    def clean(self):
        self.controls = []

    def update(self):
        self.updated = True

    def run_task(self, coroutine):
        task = asyncio.create_task(coroutine() if callable(coroutine) else coroutine)
        self.tasks.append(task)
        return task

    def show_dialog(self, dialog):
        dialog.open = True
        self.dialogs.append(dialog)

    def pop_dialog(self):
        if self.dialogs:
            dialog = self.dialogs.pop()
            dialog.open = False
            return dialog
        return None


class FakeWebSocket:
    def __init__(self, messages=None):
        self.sent_messages = []
        self.closed = False
        self._messages = list(messages or [])

    async def send(self, data):
        self.sent_messages.append(data)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._messages:
            return self._messages.pop(0)
        raise StopAsyncIteration

    async def close(self):
        self.closed = True


class FakeServerHandle:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True

    async def wait_closed(self):
        self.closed = True


@pytest.mark.asyncio
async def test_home_view_has_buttons():
    """Test that home view has host and join buttons."""
    page = FakePage()
    router = Router(page)

    view = await home.build_home_view(page, router)

    assert view is not None
    buttons = [c for c in view.content.controls if hasattr(c, "on_click")]
    assert len(buttons) == 2


@pytest.mark.asyncio
async def test_player_login_view_connect_flow(monkeypatch):
    """Test player login view connection flow."""
    page = FakePage()

    # Create a mock router that tracks navigation calls
    class MockRouter:
        def __init__(self):
            self.navigated_to = None
            self.nav_params = None

        async def navigate(self, route, params=None):
            self.navigated_to = route
            self.nav_params = params

    router = MockRouter()
    fake_ws = FakeWebSocket()

    async def fake_connect(uri):
        return fake_ws

    monkeypatch.setattr(player_login.websockets, "connect", fake_connect)

    view = await player_login.build_player_login_view(page, router)

    # Find input fields
    name_field = view.content.controls[1]
    ip_field = view.content.controls[2]
    port_field = view.content.controls[3]
    connect_button = view.content.controls[4]

    name_field.value = "Zac"
    ip_field.value = "127.0.0.1"
    port_field.value = "8766"

    await connect_button.on_click(None)

    assert fake_ws.sent_messages == ['{"type": "join", "name": "Zac"}']
    assert router.navigated_to == routes.PLAYER_PLAYING
    assert router.nav_params["player_name"] == "Zac"


@pytest.mark.asyncio
async def test_player_login_validation():
    """Test that player login validates inputs."""
    page = FakePage()

    class MockRouter:
        async def navigate(self, route, params=None):
            pass

    router = MockRouter()

    view = await player_login.build_player_login_view(page, router)

    name_field = view.content.controls[1]
    ip_field = view.content.controls[2]
    port_field = view.content.controls[3]
    connect_button = view.content.controls[4]
    status_text = view.content.controls[5]

    # Try to connect without filling fields
    name_field.value = ""
    ip_field.value = ""

    await connect_button.on_click(None)

    assert "Please fill" in status_text.value


@pytest.mark.asyncio
async def test_player_playing_view_buzz_functionality(monkeypatch):
    """Test player playing view buzz button functionality."""
    page = FakePage()

    class MockRouter:
        async def navigate(self, route, params=None):
            pass

    router = MockRouter()
    fake_ws = FakeWebSocket()

    connection_data = {"ws": fake_ws, "player_name": "Alice"}

    view = await player_playing.build_player_playing_view(page, router, connection_data)

    assert view is not None
    buzzer_button = view.content.controls[1]

    await buzzer_button.on_click(None)

    assert fake_ws.sent_messages == ['{"type": "buzz"}']
    assert buzzer_button.disabled is True


@pytest.mark.asyncio
async def test_server_view_has_controls():
    """Test that server view has start/stop and reset controls."""
    page = FakePage()

    class MockRouter:
        async def navigate(self, route, params=None):
            pass

    router = MockRouter()

    view = await server.build_server_view(page, router)

    assert view is not None
    assert len(view.content.controls) == 6


@pytest.mark.asyncio
async def test_server_podium_shows_buzz_order_and_resets(monkeypatch):
    page = FakePage()

    class MockRouter:
        async def navigate(self, route, params=None):
            pass

    original_server = server.BuzzosaurusServer
    servers = []

    def create_server():
        game_server = original_server()
        servers.append(game_server)
        return game_server

    async def fake_serve(*args, **kwargs):
        return FakeServerHandle()

    monkeypatch.setattr(server, "BuzzosaurusServer", create_server)
    monkeypatch.setattr(server.websockets, "serve", fake_serve)

    router = MockRouter()
    view = await server.build_server_view(page, router)
    start_button = view.content.controls[2].controls[0]
    reset_button = view.content.controls[2].controls[2]
    podium = view.content.controls[4]
    podium_row = podium.controls[1]
    other_players = podium.controls[2]

    assert all(
        column.controls[2].bgcolor == ft.Colors.WHITE for column in podium_row.controls
    )

    await start_button.on_click(None)

    servers[0].buzzes = [
        ("Alice", 10.0),
        ("Bob", 10.125),
        ("Charlie", 10.250),
        ("Dana", 10.375),
    ]
    await servers[0]._notify_state_changed()

    assert podium_row.controls[1].controls[0].value == "Alice"
    assert podium_row.controls[1].controls[1].value == "+0 ms"
    assert podium_row.controls[1].controls[2].bgcolor == ft.Colors.AMBER_400
    assert podium_row.controls[0].controls[0].value == "Bob"
    assert podium_row.controls[0].controls[1].value == "+125 ms"
    assert podium_row.controls[0].controls[2].bgcolor == ft.Colors.GREY_400
    assert podium_row.controls[2].controls[0].value == "Charlie"
    assert podium_row.controls[2].controls[2].bgcolor == ft.Colors.BROWN_300
    assert other_players.controls[1].value == "4. Dana  +375 ms"

    await reset_button.on_click(None)

    assert all(column.controls[0].value == "Waiting" for column in podium_row.controls)
    assert all(
        column.controls[2].bgcolor == ft.Colors.WHITE for column in podium_row.controls
    )
    assert other_players.controls == []


@pytest.mark.asyncio
async def test_player_playing_quit_requires_confirmation_and_closes_socket():
    page = FakePage()

    class MockRouter:
        def __init__(self):
            self.navigated_to = None

        async def navigate(self, route, params=None):
            self.navigated_to = route

    router = MockRouter()
    fake_ws = FakeWebSocket()
    view = await player_playing.build_player_playing_view(
        page, router, {"ws": fake_ws, "player_name": "Alice"}
    )
    quit_button = view.content.controls[-1]

    assert quit_button.width == 80
    await quit_button.on_click(None)
    dialog = page.dialogs[-1]
    await dialog.actions[1].on_click(None)

    assert fake_ws.closed is True
    assert router.navigated_to == routes.HOME


@pytest.mark.asyncio
async def test_host_back_requires_confirmation():
    page = FakePage()

    class MockRouter:
        def __init__(self):
            self.navigated_to = None

        async def navigate(self, route, params=None):
            self.navigated_to = route

    router = MockRouter()
    view = await server.build_server_view(page, router)
    back_button = view.content.controls[-1]

    assert back_button.width == 80
    await back_button.on_click(None)

    dialog = page.dialogs[-1]
    await dialog.actions[0].on_click(None)
    assert router.navigated_to is None

    await back_button.on_click(None)
    dialog = page.dialogs[-1]
    await dialog.actions[1].on_click(None)
    assert router.navigated_to == routes.HOME
