/* Search in the changelog, and links to versions */
(function () {
    const page = document.querySelector(".news");
    const input = page.querySelector("#changelog-search");
    const result = page.querySelector(".changelog-result");
    const releases = [...page.querySelectorAll(".release")].map(element => ({
        element,
        wasOpen: element.open,
        groups: [],
        content: element.querySelector(".release__content")
    }));

    // changes are items of lists, which may have a heading
    for (const release of releases) {
        let heading = null;
        for (const element of release.content.children) {
            if (/^H[3-6]$/.test(element.tagName))
                heading = element;
            else if (element.tagName === "UL")
                release.groups.push({ heading, items: [...element.children].map(x => ({ element: x, text: x.textContent.toLowerCase() })) });
        }
    }

    function search() {
        const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
        const isActive = words.join("").length > 1;
        let count = 0;
        let releaseCount = 0;
        page.classList.toggle("is-searching", isActive);

        for (const release of releases) {
            let matches = 0;
            for (const { heading, items } of release.groups) {
                let groupMatches = 0;
                for (const { element, text } of items) {
                    const isMatching = !isActive || words.every(x => text.includes(x));
                    element.hidden = !isMatching;
                    groupMatches += isMatching;
                }
                if (heading)
                    heading.hidden = !groupMatches;
                matches += groupMatches;
            }
            release.element.hidden = isActive && !matches;
            release.element.open = isActive ? matches > 0 : release.wasOpen;
            count += matches;
            releaseCount += matches > 0;
        }
        result.textContent = !isActive ? "" : count ? `${count} change${count === 1 ? "" : "s"} in ${releaseCount} version${releaseCount === 1 ? "" : "s"}` : "No change matches your search.";
    }

    function openTarget() {
        const target = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1)));
        const release = releases.find(x => target && x.element.contains(target));
        if (!release)
            return;
        release.element.open = release.wasOpen = true;
        target.scrollIntoView();
    }

    for (const release of releases) {
        release.element.querySelector("summary").addEventListener("click", () => {
            if (!page.classList.contains("is-searching"))
                release.wasOpen = !release.element.open;
        });
    }
    for (const link of page.querySelectorAll(".changelog-series a")) {
        link.addEventListener("click", () => {
            input.value = "";
            search();
            setTimeout(openTarget);
        });
    }
    input.addEventListener("input", search);
    page.querySelector(".changelog-search").hidden = false;
    openTarget();
})();
