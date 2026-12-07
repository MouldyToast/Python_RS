export function runeliteImage(file) {
    return `/runelite/${file}`;
}

export function imageIcon(src) {
    return ({ label }) => {
        const icon = document.createElement("img");
        icon.className = "rl-sidebar-icon-img";
        icon.src = src;
        icon.alt = label;
        icon.width = 16;
        icon.height = 16;
        icon.draggable = false;
        return icon;
    };
}
