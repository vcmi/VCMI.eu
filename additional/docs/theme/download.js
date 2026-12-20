/* Selects build of VCMI for the platform of the visitor, and shows details of the latest release */
(function () {
    const page = document.querySelector(".download");

    function detectPlatform() {
        const agent = navigator.userAgent;
        // the order matters: agents of iOS contain "Mac OS X", and agents of Android contain "Linux"
        if (/Windows Phone|CrOS/.test(agent))
            return null;
        if (/iPhone|iPad|iPod/.test(agent))
            return "ios";
        if (/Android/.test(agent))
            return "android";
        if (/Windows/.test(agent))
            return "windows";
        if (/Macintosh/.test(agent))
            return navigator.maxTouchPoints > 1 ? "ios" : "macos"; // iPad claims to be a Mac, but no Mac has a touchscreen
        if (/Linux/.test(agent))
            return "linux";
        return null;
    }

    /** Returns null if the architecture is not known */
    async function detectArchitecture(platform) {
        try {
            // user agents always claim to be x64 on Windows and Intel on macOS
            const { architecture, bitness } = await navigator.userAgentData.getHighEntropyValues(["architecture", "bitness"]);
            const result = { "arm-64": "arm64", "x86-64": "x64", "x86-32": "x86" }[architecture + "-" + bitness];
            if (result)
                return result;
        } catch {
            // only supported by browsers based on Chromium
        }
        const agent = navigator.userAgent;
        if (platform === "macos")
            return null;
        if (/aarch64|arm64/i.test(agent))
            return "arm64";
        if (/Win64|WOW64|x86_64|x64/.test(agent))
            return "x64";
        return platform === "windows" ? "x86" : null;
    }

    /** Returns links to the recommended builds: several of them, if the visitor has to decide */
    async function findBuilds(platform) {
        const getLink = build => page.querySelector(`[data-build="${build}"]`);
        const store = { linux: "linux-flathub", android: "android-store", ios: "ios-testflight" }[platform];
        if (store)
            return [getLink(store)];
        const link = getLink(`${platform}-${await detectArchitecture(platform)}`);
        return link ? [link] : [...page.querySelectorAll(`[data-build^="${platform}-"]`)];
    }

    async function showRecommendation() {
        const platform = detectPlatform();
        if (!platform)
            return;
        page.querySelector(`[data-platform="${platform}"]`).classList.add("download-platform--detected");

        const builds = await findBuilds(platform);
        const main = page.querySelector(".download-main");
        const template = main.querySelector(".home-button");
        main.querySelector(".home-actions").replaceChildren(...builds.map(build => {
            const button = template.cloneNode(true);
            button.href = build.href;
            button.querySelector("span:not(.home-icon)").textContent = build.dataset.button;
            return button;
        }));
        const other = document.createElement("a");
        other.href = "#other-platforms";
        other.textContent = "Other platforms and versions";
        main.querySelector(".download-note").replaceChildren(builds.length === 1 ? builds[0].dataset.note + ". " : "Not sure? The Apple menu, About This Mac shows your chip. ", other);
        main.classList.add("download-main--changed");
    }

    async function loadRelease() {
        const url = page.dataset.release;
        const cached = sessionStorage.getItem(url);
        if (cached)
            return JSON.parse(cached);
        const response = await fetch(url);
        if (!response.ok)
            throw new Error("status " + response.status);
        const { tag_name: version, published_at: date, assets } = await response.json();
        const release = { version, date, sizes: Object.fromEntries(assets.map(x => [x.name, x.size])) };
        sessionStorage.setItem(url, JSON.stringify(release)); // number of requests is limited
        return release;
    }

    async function showRelease() {
        try {
            const { version, date, sizes } = await loadRelease();
            const element = page.querySelector(".download-release");
            element.textContent = `Version ${version}, released on ${new Date(date).toLocaleDateString("en", { dateStyle: "long" })}`;
            element.hidden = false;
            for (const link of page.querySelectorAll(".download-files [data-file]")) {
                const size = sizes[link.dataset.file];
                if (!size)
                    continue;
                const label = document.createElement("span");
                label.className = "download-size";
                label.textContent = Math.round(size / 1e6) + " MB";
                link.append(label);
            }
        } catch (error) {
            console.debug("Could not load details of the release:", error);
        }
    }

    for (const button of page.querySelectorAll("[data-copy]")) {
        button.addEventListener("click", async () => {
            try {
                await navigator.clipboard.writeText(button.dataset.copy);
                button.textContent = "Copied";
            } catch {
                button.textContent = "Failed";
            }
            setTimeout(() => { button.textContent = "Copy"; }, 1500);
        });
    }

    showRecommendation();
    showRelease();
    window.vcmiHome.revealOnScroll(page.querySelectorAll(".download-platform, .download-data__inner > *, .download-section > .download-links"));
})();
