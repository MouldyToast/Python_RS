// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export const MIN_GAME_WIDTH = 765;
export const RAIL_WIDTH = 26;
export const PANEL_WIDTH = 242;
export const LARGE_ICON_ZOOM = 1.5;
export function railWidth(largeIcons) {
    return RAIL_WIDTH * (largeIcons ? LARGE_ICON_ZOOM : 1);
}
export function dockedMinWidth(largeIcons) {
    return MIN_GAME_WIDTH + railWidth(largeIcons) + PANEL_WIDTH;
}
export function dockedPanelFits(windowWidth, largeIcons) {
    return windowWidth >= dockedMinWidth(largeIcons);
}
