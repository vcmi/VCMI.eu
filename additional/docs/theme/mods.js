/* Filters and sorts the overview of mods */
(function () {
    const INITIAL_COUNT = 32;

    const page = document.querySelector(".mods");
    const list = page.querySelector(".mods-list");
    const cards = [...list.children];
    const search = page.querySelector("#mods-search");
    const sort = page.querySelector("#mods-sort");
    const buttons = [...page.querySelectorAll(".mods-types button")];
    const more = page.querySelector(".mods-more");
    const language = page.querySelector("#mods-language");
    const texts = new Map(cards.map(x => [x, x.textContent.toLowerCase()]));

    // selection is part of the address, so that it can be shared and is kept when a visitor returns to the page
    const parameters = new URLSearchParams(location.search.includes("tab=") ? "" : location.search);
    let showAll = false;
    let type = parameters.get("type") || "";
    if (!buttons.some(x => x.dataset.type === type))
        type = "";
    search.value = parameters.get("search") || "";
    sort.value = parameters.get("sort") || "stars";
    if (!sort.value)
        sort.value = "stars";
    language.value = parameters.get("language") || "";
    if (!language.value)
        language.value = "";

    function compare(a, b) {
        const order = sort.value === "name" ? 0 : b.dataset[sort.value] - a.dataset[sort.value];
        return order || a.dataset.name.localeCompare(b.dataset.name);
    }

    function update() {
        const words = search.value.toLowerCase().split(/\s+/).filter(Boolean);
        let count = 0;
        for (const card of list.children) {
            const isMatching = (!type || card.dataset.type === type) && (!language.value || card.dataset.languages.split(" ").includes(language.value))
                && words.every(x => texts.get(card).includes(x));
            count += isMatching;
            card.hidden = !isMatching || (!showAll && count > INITIAL_COUNT);
        }
        more.hidden = showAll || count <= INITIAL_COUNT;
        more.textContent = `Show ${count - INITIAL_COUNT} more`;
        for (const button of buttons)
            button.setAttribute("aria-pressed", button.dataset.type === type);
        page.querySelector(".mods-empty").hidden = count > 0;
    }

    function storeSelection() {
        const entries = Object.entries({
            type, search: search.value.trim(), sort: sort.value === "stars" ? "" : sort.value,
            language: language.value
        }).filter(x => x[1]);
        const query = new URLSearchParams(entries).toString();
        history.replaceState(history.state, "", location.pathname + (query && "?" + query));
    }

    search.addEventListener("input", () => {
        update();
        storeSelection();
    });
    language.addEventListener("change", () => {
        update();
        storeSelection();
    });
    sort.addEventListener("change", () => {
        list.append(...cards.sort(compare));
        update();
        storeSelection();
    });
    for (const button of buttons) {
        button.addEventListener("click", () => {
            type = button.dataset.type;
            update();
            storeSelection();
        });
    }

    more.addEventListener("click", () => {
        showAll = true;
        update();
    });

    if (sort.value !== "stars")
        list.append(...cards.sort(compare));
    update();
})();
