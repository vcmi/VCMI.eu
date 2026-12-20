(function () {
    const { countUp, revealOnScroll } = window.vcmiHome;
    const home = document.querySelector(".home");

    async function showStats() {
        const container = home.querySelector(".home-stats");
        try {
            const response = await fetch(container.dataset.url, { credentials: "omit" });
            if (!response.ok)
                throw new Error("status " + response.status);
            const stats = await response.json();
            container.classList.remove("home-stats--loading");

            for (const element of container.querySelectorAll("[data-stat]")) {
                const value = Number(element.dataset.stat.split(".").reduce((node, key) => node?.[key], stats));
                if (Number.isFinite(value)) {
                    countUp(element, value);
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

    const hero = home.querySelector(".home-hero");
    if (window.startShield)
        startShield(hero);
    else
        hero.classList.add("home-hero--image");
})();
