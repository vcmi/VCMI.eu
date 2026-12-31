/* Shows that content continues at the side, since most systems only show scroll bars while the pointer is above them */
(function () {
    const SELECTOR = ".md-typeset__scrollwrap, .lobby-scroll, .screenshots, .mods-types";
    const FADE_WIDTH = 70;
    const ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8.590 16.580 13.170 12 8.590 7.410 10 6l6 6-6 6z"/></svg>';

    function addHint(content) {
        const hint = document.createElement("div");
        hint.className = "scroll-hint";
        content.before(hint);
        hint.append(content);
        content.classList.add("scroll-hint__content");

        const [back, forward] = [-1, 1].map(direction => {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "scroll-hint__button" + (direction < 0 ? " scroll-hint__button--back" : "");
            button.ariaLabel = direction < 0 ? "Scroll back" : "Scroll to the right";
            button.innerHTML = ICON;
            button.hidden = true;
            button.addEventListener("click", () => {
                const behavior = matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
                content.scrollBy({ left: direction * content.clientWidth * .75, behavior });
            });
            hint.append(button);
            return button;
        });

        function update() {
            const hiddenLeft = content.scrollLeft;
            const hiddenRight = content.scrollWidth - content.clientWidth - content.scrollLeft;
            back.hidden = hiddenLeft < 8;
            forward.hidden = hiddenRight < 8;
            content.style.setProperty("--fade-left", Math.min(FADE_WIDTH, hiddenLeft) + "px");
            content.style.setProperty("--fade-right", Math.min(FADE_WIDTH, Math.max(0, hiddenRight)) + "px");
        }
        content.addEventListener("scroll", update, { passive: true });
        new ResizeObserver(update).observe(content);
        for (const child of content.children)
            new ResizeObserver(update).observe(child);
    }

    /** Adds hints to content that is created by scripts of a page */
    function addHints(root) {
        for (const content of root.querySelectorAll(SELECTOR))
            if (!content.classList.contains("scroll-hint__content"))
                addHint(content);
    }
    window.addScrollHints = addHints;

    // called for every page, including those that are loaded by instant navigation. The theme wraps tables at the same time
    document$.subscribe(() => requestAnimationFrame(() => addHints(document)));
})();
