"""Mount ordinary test interfaces on their canonical main and side targets."""
from api.player_output.ui_api import MAINMODAL, SIDEMODAL
from engine.game.ui.user_interface_map import UserInterfaceMap
from net.interface_codecs import pack_combined


def modal_ui(*interfaces):
    ui = UserInterfaceMap()
    for target, interface in zip((MAINMODAL, SIDEMODAL), interfaces):
        ui.mount(pack_combined(*target), interface, overlay=False)
    return ui
