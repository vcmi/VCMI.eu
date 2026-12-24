/* Tabs of the overview of mods with towns, creatures, heroes, artifacts and spells of all mods. Data is created by src/build_mod_browser.py */
(function () {
    const PAGE_SIZE = 100;
    const MAX_COMPARED = 4;
    const page = document.querySelector(".mods");
    const tabs = page.querySelector(".mods-tabs");
    const panel = page.querySelector(".browser");
    if (!tabs || !panel)
        return;

    const creatureStats = ["Attack", "Defense", "Damage", "Health", "Speed", "Growth", "AI value"];
    const statValue = (item, name) => name === "Damage" ? (item.s[2] + item.s[3]) / 2 : item.s[{ Attack: 0, Defense: 1, Health: 4, Speed: 5, Growth: 6, "AI value": 7 }[name]];

    // filters: field name and label. Values of the filters are taken from the data
    const TYPES = {
        updates: { layout: "updates", filters: [["t", "Type"]], sorts: { date: "Date", name: "Name" } },
        towns: { layout: "cards", compare: "town", views: { cards: "Cards", lineups: "Lineups" }, filters: [["a", "Alignment"]], sorts: { name: "Name", mod: "Mod" } },
        creatures: { layout: "table", compare: "creature", filters: [["l", "Level"], ["t", "Town"]], sorts: { level: "Level", name: "Name", mod: "Mod", ...Object.fromEntries(creatureStats.map(x => [x, x])) } },
        heroes: { layout: "cards", filters: [["c", "Class"], ["g", "Gender"]], sorts: { name: "Name", mod: "Mod" } },
        artifacts: { layout: "entries", filters: [["c", "Class"], ["s", "Slot"]], sorts: { name: "Name", mod: "Mod" } },
        spells: { layout: "entries", filters: [["l", "Level"], ["k", "School"]], sorts: { level: "Level", name: "Name", mod: "Mod" } }
    };

    const parameters = new URLSearchParams(location.search);
    const cache = {};
    let state = null;
    let requested = null; // tab whose data is loaded
    let modsQuery = location.search.includes("tab=") ? "" : location.search; // filters of the list of mods, which mods.js stores

    function create(name, className, text) {
        const element = document.createElement(name);
        if (className)
            element.className = className;
        if (text !== undefined && text !== null)
            element.textContent = text;
        return element;
    }

    function storeSelection() {
        const values = state ? { tab: state.type, view: state.view === state.defaultView ? "" : state.view, compare: state.compare.join(","), search: state.search, sort: state.sort === state.defaultSort ? "" : state.sort, order: state.descending === null ? "" : (state.descending ? "desc" : "asc"), ...state.filters } : {};
        const query = new URLSearchParams(Object.entries(values).filter(x => x[1] !== "" && x[1] !== undefined)).toString();
        history.replaceState(history.state, "", location.pathname + (state ? (query && "?" + query) : modsQuery));
    }

    async function load(type) {
        if (!cache[type]) {
            const response = await fetch(panel.dataset.data + type + ".json");
            if (!response.ok)
                throw new Error("status " + response.status);
            cache[type] = await response.json();
        }
        return cache[type];
    }

    function getValues(item, field) {
        const value = item[field];
        return Array.isArray(value) ? value : [value];
    }

    function compare(a, b) {
        const { sort, data } = state;
        if (sort === "level" && !a.l !== !b.l)
            return a.l ? -1 : 1; // objects without level, e.g. war machines, are listed last
        let result;
        if (sort === "name")
            result = a.n.localeCompare(b.n);
        else if (sort === "date")
            result = b.d.localeCompare(a.d);
        else if (sort === "mod")
            result = data.mods[a.m].localeCompare(data.mods[b.m]);
        else if (sort === "level")
            result = a.l - b.l;
        else
            result = statValue(a, sort) - statValue(b, sort);
        if (state.descending ?? (sort !== "name" && sort !== "mod" && sort !== "level" && sort !== "date"))
            result = -result;
        return result || a.n.localeCompare(b.n);
    }

    function getMatches() {
        const words = state.search.toLowerCase().split(/\s+/).filter(Boolean);
        return state.data.items.filter(item => {
            for (const [field, value] of Object.entries(state.filters))
                if (value !== "" && !getValues(item, field).map(String).includes(value))
                    return false;
            const creatures = state.type === "towns" ? item.c.flatMap(([, units]) => units.map(x => x[0])) : [];
            const text = [item.n, item.t, item.p, item.d, item.a, item.v, state.data.mods?.[item.m], ...(Array.isArray(item.c) ? [] : [item.c]), ...(state.type === "updates" ? item.c : []),
                ...creatures, ...(item.k || []), ...(item.s && typeof item.s[0] === "string" ? item.s : [])].join(" ").toLowerCase();
            return words.every(x => text.includes(x));
        }).sort(compare);
    }

    function createImage(name, className) {
        if (!name)
            return create("span", className + " browser__no-image");
        const img = create("img", className + " off-glb");
        img.src = panel.dataset.images + name;
        img.alt = "";
        img.loading = "lazy";
        return img;
    }

    function createModLink(item) {
        const link = create("a", "browser__mod", state.data.mods[item.m]);
        link.href = "../" + item.u.split("#")[0];
        return link;
    }

    function createObjectLink(item, className) {
        const link = create("a", className, item.n);
        link.href = "../" + item.u;
        return link;
    }

    function toggleCompared(item) {
        const index = state.compare.indexOf(item.u);
        if (index >= 0)
            state.compare.splice(index, 1);
        else if (state.compare.length < MAX_COMPARED)
            state.compare.push(item.u);
        render();
    }

    function createCompareButton(item) {
        const button = create("button", "browser-compare-toggle", "Compare");
        button.type = "button";
        button.ariaPressed = String(state.compare.includes(item.u));
        button.disabled = !state.compare.includes(item.u) && state.compare.length >= MAX_COMPARED;
        button.addEventListener("click", () => toggleCompared(item));
        return button;
    }

    /** Table with the selected objects side by side. Best values are highlighted */
    function renderComparison() {
        const element = state.elements.compare;
        const items = state.compare.map(u => state.data.items.find(x => x.u === u)).filter(Boolean);
        element.hidden = !items.length;
        if (!items.length)
            return element.replaceChildren();
        const noun = TYPES[state.type].compare;

        const table = create("table", "browser-compare__table");
        const head = create("tr");
        head.append(create("th"));
        for (const item of items) {
            const cell = create("th");
            const remove = create("button", "browser-compare__remove", "×");
            remove.type = "button";
            remove.ariaLabel = "Remove " + item.n + " from comparison";
            remove.addEventListener("click", () => toggleCompared(item));
            const details = state.type === "towns" ? (item.a ? item.a + " alignment" : "") : item.t;
            cell.append(remove, createImage(item.i, state.type === "towns" ? "browser-compare__image" : "browser-table__icon"), createObjectLink(item, "browser-compare__name"), create("span", "browser__details", details), createModLink(item));
            head.append(cell);
        }
        table.append(create("thead"), create("tbody"));
        table.tHead.append(head);

        const addRow = (label, cells, values) => {
            const row = create("tr");
            row.append(create("th", "", label));
            const best = values && new Set(values).size > 1 ? Math.max(...values.filter(Number.isFinite)) : null;
            cells.forEach((content, i) => {
                const cell = create("td", values && values[i] === best ? "is-best" : "");
                cell.append(content);
                row.append(cell);
            });
            table.tBodies[0].append(row);
        };

        if (state.type === "creatures") {
            addRow("Level", items.map(x => String(x.l || "–")));
            for (const stat of creatureStats) {
                const values = items.map(x => statValue(x, stat));
                addRow(stat, items.map(x => stat === "Damage" ? (x.s[2] === x.s[3] ? String(x.s[2]) : `${x.s[2]}–${x.s[3]}`) : String(statValue(x, stat))), values);
            }
        } else {
            const levels = [...new Set(items.flatMap(x => x.c.map(([level]) => level)))].sort((a, b) => a - b);
            for (const level of levels) {
                const units = items.map(x => x.c.find(([l]) => l === level)?.[1] || []);
                const values = units.map(x => x.length ? Math.max(...x.map(unit => unit[3])) : -1);
                addRow("Level " + level, units.map((list, i) => {
                    const content = create("div", "browser-compare__units");
                    for (const [name, icon, url] of list) {
                        const unit = create("a", "browser-lineup__unit");
                        unit.href = "../" + url;
                        unit.append(createImage(icon, "browser-lineup__icon"), create("span", "", name));
                        content.append(unit);
                    }
                    if (list.length)
                        content.append(create("span", "browser__details", "Strongest: AI value " + values[i]));
                    return content;
                }), values);
            }
        }

        const header = create("div", "browser-compare__header");
        const clear = create("button", "browser-compare__clear", "Clear comparison");
        clear.type = "button";
        clear.addEventListener("click", () => {
            state.compare = [];
            render();
        });
        header.append(create("h2", "", "Comparison"), clear);
        const hint = items.length < 2 ? create("p", "browser__details", `Select another ${noun} to compare.`) : create("p", "browser__details", `Best values are highlighted. Up to ${MAX_COMPARED} ${noun}s can be compared.`);
        const wrapper = create("div", "browser-table__scroll md-typeset__scrollwrap");
        wrapper.append(table);
        element.replaceChildren(header, hint, wrapper);
    }

    const RENDER = {
        towns(item) {
            const card = create("article", "browser-card browser-card--town");
            const link = create("a", "browser-card__link");
            link.href = "../" + item.u;
            link.append(createImage(item.i, "browser-card__image"), create("strong", "", item.n), create("span", "browser__details", item.a ? item.a + " alignment" : ""), create("span", "browser__text", item.d));
            const footer = create("div", "browser-card__footer");
            footer.append(createModLink(item), createCompareButton(item));
            card.append(link, footer);
            return card;
        },
        lineups(item) {
            const row = create("article", "browser-lineup");
            const town = create("div", "browser-lineup__town");
            const link = create("a", "browser-lineup__name");
            link.href = "../" + item.u;
            link.append(createImage(item.i, "browser-lineup__image"), create("strong", "", item.n));
            town.append(link, create("span", "browser__details", item.a ? item.a + " alignment" : ""), createModLink(item), createCompareButton(item));
            const levels = create("div", "browser-lineup__levels");
            for (const [level, units] of item.c) {
                const column = create("div", "browser-lineup__level");
                column.append(create("span", "browser__details", "Level " + level));
                for (const [name, icon, url] of units) {
                    const unit = create("a", "browser-lineup__unit");
                    unit.href = "../" + url;
                    unit.append(createImage(icon, "browser-lineup__icon"), create("span", "", name));
                    column.append(unit);
                }
                levels.append(column);
            }
            if (!item.c.length)
                levels.append(create("p", "browser__details", "This mod does not add creatures to the town."));
            row.append(town, levels);
            return row;
        },
        updates(item) {
            const entry = create("article", "browser-update");
            const image = create("a", "browser-update__image");
            image.href = "../" + item.u;
            image.tabIndex = -1;
            image.append(createImage(item.i, ""));
            const text = create("div");
            const name = create("a", "browser-entry__name", item.n);
            name.href = "../" + item.u;
            const date = new Date(item.d + "T00:00:00Z").toLocaleDateString("en", { dateStyle: "long", timeZone: "UTC" });
            const changes = create("ul");
            changes.append(...item.c.map(x => create("li", "", x)));
            text.append(create("span", "browser__details", `${date} · ${item.t}`), name, create("span", "browser__version", "Version " + item.v), changes);
            if (item.x) {
                const more = create("a", "browser__mod", `${item.x} more ${item.x === 1 ? "change" : "changes"}`);
                more.href = "../" + item.u + "#changelog";
                text.append(more);
            }
            entry.append(image, text);
            return entry;
        },
        heroes(item) {
            const card = create("article", "browser-card browser-card--hero");
            const link = create("a", "browser-card__link");
            link.href = "../" + item.u;
            link.append(createImage(item.i, "browser-card__portrait"), create("strong", "", item.n), create("span", "browser__details", [item.c, item.g].filter(Boolean).join(" · ")), create("span", "browser__specialty", item.p));
            card.append(link, createModLink(item));
            return card;
        },
        entry(item) {
            const entry = create("article", "browser-entry");
            const text = create("div");
            const details = state.type === "spells" ? [...item.k, item.l ? "level " + item.l : ""] : [item.c, ...item.s];
            text.append(createObjectLink(item, "browser-entry__name"), create("span", "browser__details", details.filter(Boolean).join(" · ")), create("p", "", item.d), createModLink(item));
            entry.append(createImage(item.i, "browser-entry__icon"), text);
            return entry;
        },
        row(item) {
            const row = create("tr");
            const select = create("td", "browser-table__select");
            const checkbox = create("input");
            checkbox.type = "checkbox";
            checkbox.ariaLabel = "Compare " + item.n;
            checkbox.checked = state.compare.includes(item.u);
            checkbox.disabled = !checkbox.checked && state.compare.length >= MAX_COMPARED;
            checkbox.addEventListener("change", () => toggleCompared(item));
            select.append(checkbox);
            const name = create("td", "browser-table__name");
            name.append(createImage(item.i, "browser-table__icon"), createObjectLink(item));
            const cells = [item.t, item.l || "–", item.s[0], item.s[1], item.s[2] === item.s[3] ? item.s[2] : `${item.s[2]}–${item.s[3]}`, item.s[4], item.s[5], item.s[6], item.s[7]];
            const mod = create("td");
            mod.append(createModLink(item));
            row.append(select, name, ...cells.map(x => create("td", "", x)), mod);
            return row;
        }
    };

    function createTable() {
        const table = create("table", "browser-table");
        const head = create("tr");
        const select = create("th");
        select.append(create("span", "browser__hidden", "Compare"));
        head.append(select);
        for (const [sort, label] of [["name", "Creature"], [null, "Town"], ["level", "Level"], ...creatureStats.map(x => [x, x]), ["mod", "Mod"]]) {
            const cell = create("th");
            if (!sort) {
                cell.textContent = label;
            } else {
                const button = create("button", "browser-table__sort", label);
                button.type = "button";
                button.dataset.sort = sort;
                if (sort === state.sort) {
                    const isDescending = state.descending ?? (sort !== "name" && sort !== "mod" && sort !== "level");
                    cell.ariaSort = isDescending ? "descending" : "ascending";
                }
                button.addEventListener("click", () => {
                    if (state.sort === sort) {
                        state.descending = !(state.descending ?? (sort !== "name" && sort !== "mod" && sort !== "level"));
                    } else {
                        state.sort = sort;
                        state.descending = null;
                    }
                    state.limit = PAGE_SIZE;
                    render();
                });
                cell.append(button);
            }
            head.append(cell);
        }
        table.append(create("thead"), create("tbody"));
        table.tHead.append(head);
        return table;
    }

    function render() {
        const matches = getMatches();
        const config = TYPES[state.type];
        const layout = state.view || config.layout;
        const results = state.elements.results;
        results.replaceChildren();
        if (config.compare)
            renderComparison();

        if (layout === "table") {
            const table = createTable();
            table.tBodies[0].append(...matches.slice(0, state.limit).map(RENDER.row));
            const wrapper = create("div", "browser-table__scroll md-typeset__scrollwrap");
            wrapper.append(table);
            results.append(wrapper);
        } else {
            const list = create("div", "browser-" + layout);
            list.append(...matches.slice(0, state.limit).map(layout === "entries" ? RENDER.entry : RENDER[state.view === "lineups" ? "lineups" : state.type]));
            if (state.type === "updates")
                results.append(create("p", "browser-note", "Mods that were updated since the repository records the date of updates."));
            results.append(list);
        }

        state.elements.count.textContent = matches.length === state.data.items.length ? `${matches.length} ${state.type}` : `${matches.length} of ${state.data.items.length} ${state.type}`;
        state.elements.more.hidden = matches.length <= state.limit;
        state.elements.more.textContent = `Show ${Math.min(PAGE_SIZE, matches.length - state.limit)} more`;
        state.elements.sort.value = state.sort;
        window.addScrollHints?.(panel);
        storeSelection();
    }

    function createControls() {
        const config = TYPES[state.type];
        const bar = create("div", "browser-filter mods-filter");
        const label = create("label", "mods-search");
        const search = create("input");
        search.type = "search";
        search.placeholder = "Search in " + state.type;
        search.ariaLabel = "Search in " + state.type;
        search.value = state.search;
        search.addEventListener("input", () => {
            state.search = search.value.trim();
            state.limit = PAGE_SIZE;
            render();
        });
        label.append(search);
        bar.append(label);

        for (const [field, name] of config.filters) {
            const values = [...new Set(state.data.items.flatMap(x => getValues(x, field)).filter(x => x !== "" && x !== null && x !== undefined && x !== 0))];
            values.sort((a, b) => typeof a === "number" ? a - b : String(a).localeCompare(String(b)));
            // values of an old link that are not offered any more would filter invisibly
            if (!values.map(String).includes(state.filters[field]))
                state.filters[field] = "";
            if (values.length < 2)
                continue;
            const select = create("select");
            select.ariaLabel = name;
            select.append(new Option(`${name}: all`, ""), ...values.map(x => new Option(String(x), String(x))));
            select.value = state.filters[field] ?? "";
            select.addEventListener("change", () => {
                state.filters[field] = select.value;
                state.limit = PAGE_SIZE;
                render();
            });
            bar.append(select);
        }

        const sort = create("select");
        sort.ariaLabel = "Sort by";
        sort.append(...Object.entries(config.sorts).map(([value, text]) => new Option("Sort by " + text.toLowerCase(), value)));
        sort.addEventListener("change", () => {
            state.sort = sort.value;
            state.descending = null;
            render();
        });
        bar.append(sort);

        if (config.views) {
            const views = create("div", "mods-types browser-views");
            views.role = "group";
            views.ariaLabel = "View";
            for (const [view, label] of Object.entries(config.views)) {
                const button = create("button", "", label);
                button.type = "button";
                button.ariaPressed = String(view === state.view);
                button.addEventListener("click", () => {
                    state.view = view;
                    for (const x of views.children)
                        x.ariaPressed = String(x === button);
                    render();
                });
                views.append(button);
            }
            bar.append(views);
        }

        const compare = create("section", "browser-compare");
        compare.hidden = true;
        const count = create("p", "browser-count");
        count.role = "status";
        const results = create("div");
        const more = create("button", "home-button mods-more");
        more.type = "button";
        more.addEventListener("click", () => {
            state.limit += PAGE_SIZE;
            render();
        });
        panel.replaceChildren(bar, compare, count, results, more);
        state.elements = { compare, count, results, more, sort };
    }

    async function show(type) {
        if (!state && type !== "mods" && !location.search.includes("tab="))
            modsQuery = location.search;
        requested = type;
        for (const tab of tabs.querySelectorAll("[data-tab]"))
            tab.ariaSelected = String(tab.dataset.tab === type);
        for (const element of page.querySelectorAll(".mods-panel"))
            element.hidden = (element.dataset.tab === "mods") !== (type === "mods");
        if (type === "mods") {
            state = null;
            storeSelection();
            return;
        }

        panel.replaceChildren(create("p", "browser-count", "Loading …"));
        try {
            const data = await load(type);
            // another tab was selected or the page was left while loading
            if (requested !== type || !panel.isConnected)
                return;
            const fromAddress = parameters.get("tab") === type;
            const sorts = Object.keys(TYPES[type].sorts);
            state = {
                type, data,
                defaultSort: sorts[0],
                defaultView: TYPES[type].views ? Object.keys(TYPES[type].views)[0] : null,
                view: TYPES[type].views ? (fromAddress && TYPES[type].views[parameters.get("view")] ? parameters.get("view") : Object.keys(TYPES[type].views)[0]) : null,
                sort: fromAddress && sorts.includes(parameters.get("sort")) ? parameters.get("sort") : sorts[0],
                descending: fromAddress && parameters.get("order") ? parameters.get("order") === "desc" : null,
                search: fromAddress ? parameters.get("search") || "" : "",
                filters: Object.fromEntries(TYPES[type].filters.map(([field]) => [field, fromAddress ? parameters.get(field) || "" : ""])),
                limit: PAGE_SIZE,
                compare: fromAddress ? (parameters.get("compare") || "").split(",").filter(u => data.items.some(x => x.u === u)).slice(0, MAX_COMPARED) : []
            };
            createControls();
            render();
        } catch (error) {
            console.warn("Could not load " + type, error);
            if (requested !== type)
                return;
            panel.replaceChildren(create("p", "browser-count", "This list could not be loaded."));
        }
    }

    for (const tab of tabs.querySelectorAll("[data-tab]"))
        tab.addEventListener("click", () => show(tab.dataset.tab));
    const initial = parameters.get("tab");
    if (initial && TYPES[initial] && tabs.querySelector(`[data-tab="${initial}"]`))
        show(initial);
})();
