/* Functions shared by the home page and the lobby page */
(function () {
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

    /** Moves elements in when they are reached */
    function revealOnScroll(elements) {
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

        for (const element of elements) {
            if (element.getBoundingClientRect().top < innerHeight)
                continue;
            element.classList.add("home-reveal");
            observer.observe(element);
        }
    }

    /** Animates number in element from zero */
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

    window.vcmiHome = { revealOnScroll, countUp };
})();
