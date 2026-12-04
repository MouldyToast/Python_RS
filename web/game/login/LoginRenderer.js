import { loadRememberedUsername } from "./LoginState.js";
import { loadTitleBackground, loadTitleFlames, loadTitleSprites } from "./renderer/assets.js";

export function createLoginRenderer(root, { onSubmit, onCancel }) {
    const background = loadTitleBackground(root);
    void Promise.allSettled([loadTitleFlames(root, background)]);
    void loadTitleSprites(root);
    const form = root.querySelector("#login-form");
    const titleActions = root.querySelector("#title-actions");
    const play = root.querySelector("#play");
    const newUser = root.querySelector("#new-user");
    const formTitle = root.querySelector("#login-form-title");
    const firstLogin = root.querySelector(".first-login");
    let titleButton = play;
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
        if (view === "title") titleButton.focus();
        if (view === "form") (username.value ? password : username).focus();
        if (view === "progress") cancel.focus();
    }

    function openForm(button, creatingAccount) {
        titleButton = button;
        formTitle.textContent = creatingAccount ? "Create an account" : "Sign in";
        firstLogin.hidden = !creatingAccount;
        password.autocomplete = creatingAccount ? "new-password" : "current-password";
        show("form");
        if (creatingAccount) {
            username.focus();
            username.select();
        }
    }

    newUser.addEventListener("click", () => openForm(newUser, true));
    play.addEventListener("click", () => openForm(play, false));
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
