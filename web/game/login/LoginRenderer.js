import { loadRememberedUsername, loadTitleMusicSetting, saveTitleMusicSetting } from "./LoginState.js";
import { SHOW_CLIENT_LOGO } from "./renderer/constants.js";
import { attachResizeObserver } from "./renderer/render/titleScene.js";
import { loadFonts, loadTitleBackground, loadTitleFlames, loadTitleLogo, loadTitleMuteSprites, loadTitleSprites } from "./renderer/assets.js";

export function createLoginRenderer(root, { onSubmit, onCancel, onTitleMusicChange }) {
    const title = attachResizeObserver(root);
    let background;
    const mute = root.querySelector("#title-mute");
    let muteSprites = [];
    let titleMusicDisabled = loadTitleMusicSetting();

    function updateMuteButton() {
        const sprite = muteSprites[Number(titleMusicDisabled)];
        mute.hidden = !loading.hidden || !sprite;
        mute.setAttribute("aria-pressed", String(titleMusicDisabled));
        if (sprite) mute.style.backgroundImage = `url("${sprite}")`;
    }

    mute.addEventListener("click", () => {
        titleMusicDisabled = !titleMusicDisabled;
        saveTitleMusicSetting(titleMusicDisabled);
        updateMuteButton();
        onTitleMusicChange?.(titleMusicDisabled);
    });
    const loading = root.querySelector("#client-loading");
    const form = root.querySelector("#login-form");
    const titleActions = root.querySelector("#title-actions");
    const play = root.querySelector("#play");
    const newUser = root.querySelector("#new-user");
    const formTitle = root.querySelector("#login-form-title");
    const firstLogin = root.querySelector(".first-login");
    let titleButton = play;
    const connecting = root.querySelector("#login-connecting");
    const connectingStatus = root.querySelector("#connecting-status");
    const connectingUsername = root.querySelector("#connecting-username");
    const status = root.querySelector("#status");
    const { username, password, remember } = form.elements;
    username.value = loadRememberedUsername();
    remember.checked = Boolean(username.value);

    function setStatus(message) {
        (connecting.hidden ? status : connectingStatus).textContent = message;
    }

    function show(view, message = "") {
        root.hidden = false;
        loading.hidden = view !== "loading";
        updateMuteButton();
        titleActions.hidden = view !== "title";
        form.hidden = view !== "form";
        connecting.hidden = view !== "connecting";
        status.textContent = "";
        connectingStatus.textContent = "";
        setStatus(message);
        if (view === "form") (username.value ? password : username).focus();
        if (view === "connecting") connecting.focus();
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
        titleButton.focus();
    });
    root.addEventListener("keydown", event => {
        if (event.key !== "Escape" || connecting.hidden) return;
        event.preventDefault();
        onCancel();
    });
    form.addEventListener("submit", event => {
        event.preventDefault();
        const name = username.value.trim();
        if (!name) {
            setStatus("Enter a username.");
            username.focus();
            return;
        }
        connectingUsername.textContent = name;
        const secret = password.value;
        password.value = "";
        onSubmit({ username: name, password: secret }, remember.checked);
    });

    return {
        async loadTitleBackground(manifest, fetchGroup) {
            background = await loadTitleBackground(root, manifest, fetchGroup);
            title.setBackground(background);
        },
        loadLogoImage(cache) {
            if (SHOW_CLIENT_LOGO) return loadTitleLogo(root, cache.sprites);
        },
        get titleMusicDisabled() { return titleMusicDisabled; },
        loadTitleSprites(cache, palettes) {
            return Promise.all([
                loadTitleSprites(root, cache.sprites).then(title.draw),
                loadTitleFlames(root, background, cache.sprites, palettes),
                loadTitleMuteSprites(cache.sprites).then(sprites => { muteSprites = sprites; }),
            ]);
        },
        async loadFonts(cache) { this.fonts = await loadFonts(root, cache); },
        show,
        setStatus,
        hide() { root.hidden = true; },
    };
}
