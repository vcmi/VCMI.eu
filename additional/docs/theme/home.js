(function () {
    const home = document.querySelector(".home");
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

    function revealOnScroll() {
        if (reducedMotion || !("IntersectionObserver" in window))
            return;

        const observer = new IntersectionObserver(entries => {
            for (const entry of entries) {
                if (entry.isIntersecting) {
                    entry.target.classList.add("home-reveal--visible");
                    observer.unobserve(entry.target);
                }
            }
        }, { rootMargin: "0px 0px -12% 0px" });

        for (const element of home.querySelectorAll(".home-feature > *, .home-gallery > *, .home-platforms > h2, .home-platforms li, .home-community > *")) {
            if (element.getBoundingClientRect().top < innerHeight)
                continue;
            element.classList.add("home-reveal");
            observer.observe(element);
        }
    }

    function countUp(element, value) {
        const duration = reducedMotion ? 0 : 1200;
        const start = performance.now();

        function update(now) {
            const progress = duration ? Math.min(1, Math.max(0, (now - start) / duration)) : 1;
            element.textContent = Math.round(value * (1 - (1 - progress) ** 3)).toLocaleString("en");
            if (progress < 1)
                requestAnimationFrame(update);
        }
        update(start);
    }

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

    revealOnScroll();
    showStats();

    const hero = home.querySelector(".home-hero");
    if (window.startShield)
        startShield(hero);
    else
        hero.classList.add("home-hero--image");
})();
