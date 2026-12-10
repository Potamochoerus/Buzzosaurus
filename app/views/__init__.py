import flet as ft


def show_leave_confirmation(page: ft.Page, on_confirm) -> ft.AlertDialog:
    """Show a modal confirmation before leaving the current view."""

    async def cancel(e):
        page.pop_dialog()

    async def confirm(e):
        page.pop_dialog()
        await on_confirm()

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Quit game?"),
        actions=[
            ft.TextButton("No", on_click=cancel),
            ft.TextButton("Yes", on_click=confirm),
        ],
    )
    page.show_dialog(dialog)
    return dialog
