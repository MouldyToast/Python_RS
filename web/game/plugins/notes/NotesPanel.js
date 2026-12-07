import { NavigationButton } from "../../../runelite/client/ui/NavigationButton.js";
import { imageIcon, runeliteImage } from "../../../runelite/client/ui/runeliteImages.js";

export function NotesPanel({ plugin }) {
    const panel = document.createElement("div");
    panel.className = "rl-sidebar-panel-content";
    const notes = document.createElement("textarea");
    notes.className = "rl-sidebar-notes-input";
    notes.placeholder = "Write your notes here.";
    notes.setAttribute("aria-label", "Notes");
    notes.value = plugin.getState().config.notes;
    notes.addEventListener("input", () => plugin.setConfig({ notes: notes.value }));
    panel.append(notes);
    const dispose = plugin.subscribe(() => {
        const { notes: value } = plugin.getState().config;
        if (notes.value !== value) notes.value = value;
    });
    return { element: panel, dispose };
}

export function createNotesNavigationButton(plugin) {
    return NavigationButton.builder()
        .tooltip("Notes")
        .icon(imageIcon(runeliteImage("notes_icon.png")))
        .priority(7)
        .panel(() => NotesPanel({ plugin }))
        .build();
}
