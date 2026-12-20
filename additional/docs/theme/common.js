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

    /** Animates number in element from its previous value */
    function countUp(element, value) {
        const previous = Number(element.dataset.value || 0);
        const duration = reducedMotion || previous === value ? 0 : 1200;
        const start = performance.now();
        element.dataset.value = value;

        function update(now) {
            if (Number(element.dataset.value) !== value)
                return;
            const progress = duration ? Math.min(1, Math.max(0, (now - start) / duration)) : 1;
            element.textContent = Math.round(previous + (value - previous) * (1 - (1 - progress) ** 3)).toLocaleString("en");
            if (progress < 1)
                requestAnimationFrame(update);
        }
        update(start);
    }

    window.vcmiHome = { revealOnScroll, countUp };
})();
