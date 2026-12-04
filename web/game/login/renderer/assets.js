export async function loadTitleBackground(root) {
    const image = new Image();
    image.className = "title-cache-art";
    image.alt = "";
    image.src = "/title/background";
    try {
        await image.decode();
    } catch {
        return;
    }
    root.querySelector(".title-landscape").replaceChildren(image);
}
