(function () {
    const { revealOnScroll } = window.vcmiHome;
    const home = document.querySelector(".home");

    async function showStats() {
        const container = home.querySelector(".home-lobby");
        try {
            const response = await fetch(container.dataset.url, { credentials: "omit" });
            if (!response.ok)
                throw new Error("status " + response.status);
            const stats = await response.json();
            container.classList.remove("home-lobby--loading");

            for (const element of container.querySelectorAll("[data-stat]")) {
                const value = Number(element.dataset.stat.split(".").reduce((node, key) => node?.[key], stats));
                if (Number.isFinite(value)) {
                    element.textContent = value.toLocaleString("en");
                } else {
                    element.parentElement.remove();
                }
            }
        } catch (error) {
            container.hidden = true;
            console.debug("Could not fetch lobby stats:", error);
        }
    }

    revealOnScroll(home.querySelectorAll(".home-feature > *, .home-gallery > *, .home-platforms > h2, .home-platforms li, .home-community > *"));
    showStats();
})();
