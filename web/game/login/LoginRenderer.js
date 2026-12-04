import { loadRememberedUsername } from "./LoginState.js";
import { loadTitleBackground, loadTitleSprites } from "./renderer/assets.js";

export function createLoginRenderer(root, { onSubmit, onCancel }) {
    void loadTitleBackground(root);
    void loadTitleSprites(root);
    const form = root.querySelector("#login-form");
    const titleActions = root.querySelector("#title-actions");
    const play = root.querySelector("#play");
    const progress = root.querySelector("#login-progress");
    const cancel = root.querySelector("#login-cancel");
    const status = root.querySelector("#status");
    const { username, password, remember } = form.elements;
    username.value = loadRememberedUsername();
    remember.checked = Boolean(username.value);

    function setStatus(message) {
        status.textContent = message;
    }

    function show(view, message = "") {
        root.hidden = false;
        titleActions.hidden = view !== "title";
        form.hidden = view !== "form";
        progress.hidden = view !== "progress";
        setStatus(message);
        if (view === "title") play.focus();
        if (view === "form") (username.value ? password : username).focus();
        if (view === "progress") cancel.focus();
    }

    play.addEventListener("click", () => show("form"));
    root.querySelector("#login-back").addEventListener("click", () => {
        password.value = "";
        show("title");
    });
    cancel.addEventListener("click", onCancel);
    form.addEventListener("submit", event => {
        event.preventDefault();
        const name = username.value.trim();
        if (!name) {
            setStatus("Enter a username.");
            username.focus();
            return;
        }
        const secret = password.value;
        password.value = "";
        onSubmit({ username: name, password: secret }, remember.checked);
    });

    return {
        show,
        setStatus,
        hide() { root.hidden = true; },
    };
}
