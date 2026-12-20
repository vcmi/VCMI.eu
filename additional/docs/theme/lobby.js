/* Content of the lobby page, based on API of the lobby: https://api.vcmi.eu */
(function () {
    const UPDATE_INTERVAL = 60000;
    const HOUR = 3600000;
    const MAX_BARS = 7;
    const BUILT_IN_MODS = ["core", "vcmi"];

    // room was either started, or cancelled before the game. Other rooms are waiting for players
    const PLAYED_STATES = ["busy", "closed"];
    const ROOM_STATES = {
        public: { label: "Open", icon: "M12 2C6.5 2 2 6.5 2 12s4.500 10 10 10 10-4.500 10-10S17.500 2 12 2m-2 14.500v-9l6 4.500z" },
        private: { label: "Invitation only", icon: "M12 17a2 2 0 0 0 2-2 2 2 0 0 0-2-2 2 2 0 0 0-2 2 2 2 0 0 0 2 2m6-9a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2h1V6a5 5 0 0 1 10 0v2zm-6-5a3 3 0 0 0-3 3v2h6V6a3 3 0 0 0-3-3" },
        busy: { label: "Playing", icon: "M6.920 5H5l9 9 1-.94m4.960 6.060-.84.840a.996.996 0 0 1-1.410 0l-3.120-3.120-2.680 2.660-1.410-1.410 1.420-1.420L3 7.750V3h4.750l8.920 8.920 1.420-1.420 1.410 1.410-2.670 2.670 3.120 3.120c.4.400.4 1.030.01 1.420" }
    };

    const { countUp, revealOnScroll } = window.vcmiHome;
    const page = document.querySelector(".lobby");
    const status = page.querySelector(".lobby-status");
    const tooltip = page.querySelector(".lobby-tooltip");
    const find = id => page.querySelector("#lobby-" + id);

    let modIndex = {};
    let hours = [];
    let updatedAt = null;

    function create(name, className, text) {
        const element = document.createElement(name);
        if (className)
            element.className = className;
        if (text !== undefined)
            element.textContent = text;
        return element;
    }

    function createSvg(name, attributes, text) {
        const element = document.createElementNS("http://www.w3.org/2000/svg", name);
        for (const [key, value] of Object.entries(attributes))
            element.setAttribute(key, value);
        if (text !== undefined)
            element.textContent = text;
        return element;
    }

    const formatNumber = value => Math.round(value).toLocaleString("en");
    const formatPercent = share => share > 0 && share < .01 ? "<1%" : Math.round(share * 100) + "%";
    const formatHour = time => new Date(time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    const pluralize = (count, word) => `${formatNumber(count)} ${word}${count === 1 ? "" : "s"}`;

    function formatAge(milliseconds) {
        const minutes = Math.max(0, Math.round(milliseconds / 60000));
        if (minutes < 1)
            return "just now";
        if (minutes < 60)
            return `${minutes} min ago`;
        return `${Math.floor(minutes / 60)} h ${minutes % 60} min ago`;
    }

    async function load(url) {
        const response = await fetch(url, { credentials: "omit" });
        if (!response.ok)
            throw new Error(`status ${response.status} of ${url}`);
        return response.json();
    }

    /** Returns IDs of used mods without their submods */
    function getMods(room) {
        const ids = new Set((room.mods || []).map(x => x.modId.split(".")[0]));
        return [...ids].filter(x => !BUILT_IN_MODS.includes(x));
    }

    function getModName(id) {
        const name = modIndex[id]?.name || id.replace(/[-_]/g, " ");
        return name.charAt(0).toUpperCase() + name.slice(1);
    }

    /** Returns [value, count] of the most common values */
    function countValues(values) {
        const counts = new Map();
        for (const value of values)
            counts.set(value, (counts.get(value) || 0) + 1);
        return [...counts].sort((a, b) => b[1] - a[1]);
    }

    function showTooltip(value, label, x, y) {
        tooltip.replaceChildren(create("b", "", value), label);
        tooltip.hidden = false;
        const { width, height } = tooltip.getBoundingClientRect();
        const left = Math.min(innerWidth - width - 8, Math.max(8, x - width / 2));
        const top = y - height - 12 < 8 ? y + 20 : y - height - 12;
        tooltip.style.transform = `translate(${Math.round(left)}px, ${Math.round(top)}px)`;
    }

    function hideTooltip() {
        tooltip.hidden = true;
    }

    // Rooms

    function createRoom(room, popularMods) {
        const { label, icon } = ROOM_STATES[room.status];
        const element = create("li", "lobby-room lobby-room--" + room.status);

        const svg = createSvg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" });
        svg.append(createSvg("path", { d: icon }));
        const iconElement = create("span", "lobby-room__icon");
        iconElement.append(svg);

        const title = create("span", "lobby-room__title", room.description || "Room without description");
        title.title = title.textContent;

        const mods = getMods(room).sort((a, b) => popularMods.indexOf(a) - popularMods.indexOf(b)).map(getModName);
        const modText = mods.length > 2 ? `${mods.slice(0, 2).join(", ")} and ${pluralize(mods.length - 2, "more mod")}` : mods.join(", ") || "no mods";
        const info = [`up to ${room.playerLimit} players`, "VCMI " + room.version, formatAge(Date.now() - Date.parse(room.createdAt)), modText].join(" · ");

        element.append(iconElement, title, create("span", "lobby-room__status", label), create("span", "lobby-room__info", info));
        return element;
    }

    function showRooms(rooms) {
        const order = Object.keys(ROOM_STATES);
        const active = rooms.filter(x => order.includes(x.status));
        active.sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status) || Date.parse(b.createdAt) - Date.parse(a.createdAt));
        const popularMods = countValues(rooms.flatMap(getMods)).map(x => x[0]);
        find("rooms").replaceChildren(...active.map(x => createRoom(x, popularMods)));
        find("no-open-rooms").hidden = active.some(x => x.status !== "busy");
    }

    // Charts

    /** bars -- objects with name, value, text, details and optional url. Elements are reused, so that changes are animated */
    function showBars(container, bars, maximum) {
        while (container.children.length > bars.length)
            container.lastElementChild.remove();

        bars.forEach((bar, i) => {
            let row = container.children[i];
            const isNew = !row;
            if (isNew) {
                row = create("li");
                row.append("", "", create("span", "lobby-bars__bar"));
                row.addEventListener("pointermove", event => showTooltip(row.dataset.value, row.dataset.details, event.clientX, event.clientY));
                row.addEventListener("pointerleave", hideTooltip);
                container.append(row);
            }
            const name = create(bar.url ? "a" : "span", "lobby-bars__name", bar.name);
            if (bar.url)
                name.href = bar.url;
            const mark = row.querySelector(".lobby-bars__bar");
            row.replaceChildren(name, create("span", "lobby-bars__value", bar.text), mark);
            row.dataset.value = bar.text;
            row.dataset.details = bar.details;
            if (isNew)
                mark.style.setProperty("--share", 0);
            requestAnimationFrame(() => mark.style.setProperty("--share", maximum ? bar.value / maximum : 0));
        });
    }

    /** Shows how many games have each of the values, and combines rare values */
    function showShares(container, entries, total, { getName, getUrl = () => null, hasOther = true }) {
        let visible = entries;
        let other = 0;
        if (entries.length > MAX_BARS) {
            visible = entries.slice(0, hasOther ? MAX_BARS - 1 : MAX_BARS);
            other = entries.slice(visible.length).reduce((sum, x) => sum + x[1], 0);
        }
        const bars = visible.map(([value, count]) => ({ name: getName(value), url: getUrl(value), count }));
        if (hasOther && other)
            bars.push({ name: "Other", count: other });
        showBars(container, bars.map(({ name, url, count }) => ({
            name, url, value: count, text: formatPercent(count / total), details: `${name}: ${formatNumber(count)} of ${pluralize(total, "game")}`
        })), Math.max(...bars.map(x => x.count)));
    }

    /** Returns complete hours that are covered by the rooms, and the current one */
    function groupByHour(rooms, isLimited) {
        const now = Date.now();
        const oldest = isLimited ? Math.min(...rooms.map(x => Date.parse(x.createdAt))) : now - 24 * HOUR;
        // hours of time zones with an offset of e.g. 30 minutes start at different times
        const offset = new Date().getTimezoneOffset() * 60000;
        const toHour = time => Math.floor((time - offset) / HOUR) * HOUR + offset;

        const result = [];
        for (let time = toHour(oldest) + HOUR; time <= now; time += HOUR)
            result.push({ time, games: 0, cancelled: 0, isCurrent: time + HOUR > now });
        for (const room of rooms) {
            const hour = result.find(x => x.time === toHour(Date.parse(room.createdAt)));
            if (hour && PLAYED_STATES.includes(room.status))
                hour.games++;
            else if (hour && room.status === "cancelled")
                hour.cancelled++;
        }
        return result;
    }

    function getTickStep(maximum) {
        return [1, 2, 5, 10, 20, 50, 100].find(x => maximum / x <= 4) || 200;
    }

    function drawHours() {
        const container = find("hours");
        const { clientWidth: width, clientHeight: height } = container;
        if (!width || !hours.length)
            return;

        const margin = { top: 24, right: 0, bottom: 28, left: 30 };
        const peak = Math.max(...hours.map(x => x.games));
        const step = getTickStep(peak || 1);
        const maximum = Math.max(step, Math.ceil(peak / step) * step);
        const band = (width - margin.left - margin.right) / hours.length;
        const barWidth = Math.min(24, band - 2);
        const toY = value => margin.top + (height - margin.top - margin.bottom) * (1 - value / maximum);

        const svg = createSvg("svg", { viewBox: `0 0 ${width} ${height}`, tabindex: 0, role: "img", "aria-label": `Column chart of ${hours.length} hours with up to ${peak} games. The table below contains all values. Use arrow keys to read values` });
        for (let value = 0; value <= maximum; value += step) {
            svg.append(createSvg("line", { x1: margin.left, x2: width, y1: toY(value), y2: toY(value) }));
            svg.append(createSvg("text", { x: margin.left - 8, y: toY(value) + 4, "text-anchor": "end" }, value));
        }

        const labelStep = Math.ceil(46 / band);
        const groups = hours.map((hour, i) => {
            const group = createSvg("g", {});
            const x = margin.left + band * i;
            const left = x + (band - barWidth) / 2;
            const top = toY(hour.games);
            const radius = Math.min(4, toY(0) - top);
            if (hour.games)
                group.append(createSvg("path", { d: `M${left} ${toY(0)}V${top + radius}q0 ${-radius} ${radius} ${-radius}H${left + barWidth - radius}q${radius} 0 ${radius} ${radius}V${toY(0)}z` }));
            if (hour.games === peak && peak && hours.findIndex(h => h.games === peak) === i)
                group.append(createSvg("text", { class: "lobby-hours__peak", x: x + band / 2, y: top - 8, "text-anchor": "middle" }, hour.games));
            if ((hours.length - 1 - i) % labelStep === 0)
                group.append(createSvg("text", { x: x + band / 2, y: height - 6, "text-anchor": "middle" }, hour.isCurrent ? "now" : formatHour(hour.time)));
            group.append(createSvg("rect", { x, y: 0, width: band, height: toY(0), fill: "transparent" }));
            svg.append(group);
            return group;
        });

        let active = -1;
        function activate(index) {
            active = index;
            groups.forEach((group, i) => group.classList.toggle("is-active", i === index));
            if (index < 0) {
                hideTooltip();
                return;
            }
            const hour = hours[index];
            const bounds = svg.getBoundingClientRect();
            const period = hour.isCurrent ? `since ${formatHour(hour.time)}` : `${formatHour(hour.time)} to ${formatHour(hour.time + HOUR)}`;
            showTooltip(pluralize(hour.games, "game"), `${period}, ${hour.cancelled} cancelled before the start`, bounds.left + margin.left + band * (index + .5), bounds.top + toY(hour.games));
        }
        svg.addEventListener("pointermove", event => {
            const index = Math.floor((event.clientX - svg.getBoundingClientRect().left - margin.left) / band);
            activate(index >= 0 && index < hours.length ? index : -1);
        });
        svg.addEventListener("pointerleave", () => activate(-1));
        svg.addEventListener("focus", () => svg.matches(":focus-visible") && activate(hours.length - 1));
        svg.addEventListener("blur", () => activate(-1));
        svg.addEventListener("keydown", event => {
            const direction = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
            if (!direction)
                return;
            event.preventDefault();
            activate(Math.min(hours.length - 1, Math.max(0, active + direction)));
        });
        container.replaceChildren(svg);
    }

    function showHoursTable() {
        page.querySelector("#lobby-hours-table tbody").replaceChildren(...hours.map(hour => {
            const row = create("tr");
            row.append(create("td", "", formatHour(hour.time) + (hour.isCurrent ? " (until now)" : "")), create("td", "", hour.games), create("td", "", hour.cancelled));
            return row;
        }));
    }

    function showCharts(rooms, isLimited) {
        const games = rooms.filter(x => PLAYED_STATES.includes(x.status));
        const total = games.length;
        find("charts").hidden = !total;
        if (!total)
            return;

        const covered = isLimited ? (Date.now() - Math.min(...rooms.map(x => Date.parse(x.createdAt)))) / HOUR : 24;
        find("period").textContent = `Based on ${pluralize(total, "game")} of the last ${pluralize(Math.max(1, Math.round(covered)), "hour")}.`;

        hours = groupByHour(rooms, isLimited);
        drawHours();
        showHoursTable();

        const modPages = page.dataset.modPages.replace(/\/?$/, "/");
        showShares(find("mods"), countValues(games.flatMap(getMods)), total, {
            getName: getModName,
            getUrl: id => modIndex[id] ? modPages + modIndex[id].page.split("/").map(encodeURIComponent).join("/") + "/" : null,
            hasOther: false // games use several mods, so a sum would count them repeatedly
        });
        showShares(find("versions"), countValues(games.map(x => x.version)), total, { getName: x => x });
        showShares(find("seats"), countValues(games.map(x => x.playerLimit)).sort((a, b) => a[0] - b[0]), total, { getName: x => x + " players" });
    }

    function showStats(stats) {
        for (const element of page.querySelectorAll("[data-stat] ~ dt")) {
            const target = element.previousElementSibling;
            const value = Number(target.dataset.stat.split(".").reduce((node, key) => node?.[key], stats));
            element.parentElement.hidden = !Number.isFinite(value);
            if (Number.isFinite(value))
                countUp(target, value);
        }
        page.querySelector(".home-stats").classList.remove("home-stats--loading");

        for (const row of page.querySelectorAll("#lobby-numbers [data-stat]")) {
            const values = stats[row.dataset.stat] || {};
            const cells = ["lastDay", "lastWeek", "lastMonth", "lastYear", "total"].map(x => create("td", "", Number.isFinite(values[x]) ? formatNumber(values[x]) : "–"));
            row.replaceChildren(row.firstElementChild, ...cells);
        }

        const periods = [["Last 24 hours", "lastDay", 1], ["Average of the last 7 days", "lastWeek", 7], ["Average of the last 30 days", "lastMonth", 30]];
        const bars = periods.filter(([, key]) => Number.isFinite(stats.gameCount?.[key])).map(([name, key, days]) => {
            const count = stats.gameCount[key];
            return { name, value: count / days, text: formatNumber(count / days), details: `${pluralize(count, "game")} in ${days === 1 ? "24 hours" : days + " days"}` };
        });
        find("days").parentElement.hidden = !bars.length;
        showBars(find("days"), bars, Math.max(...bars.map(x => x.value)));
    }

    async function update() {
        try {
            const [stats, { rooms, limit }] = await Promise.all([load(page.dataset.stats), load(page.dataset.rooms)]);
            page.querySelector(".lobby-content").hidden = false;
            showStats(stats);
            showRooms(rooms);
            showCharts(rooms, rooms.length >= limit);
            updatedAt = new Date();
            status.textContent = `Updated at ${formatHour(updatedAt)}, refreshes every minute.`;
        } catch (error) {
            console.warn("Could not load data of the lobby:", error);
            status.textContent = updatedAt
                ? `Could not refresh, this is the state of ${formatHour(updatedAt)}. Trying again every minute.`
                : "The lobby does not respond at the moment. Trying again every minute.";
            if (!updatedAt)
                page.querySelector(".home-stats").hidden = true;
        }
        if (updatedAt)
            page.querySelector(".home-stats").hidden = false;
    }

    async function start() {
        modIndex = await load(page.dataset.mods).catch(() => ({})); // names are derived from IDs without it
        await update();
        revealOnScroll(page.querySelectorAll(".lobby-section + .lobby-section > *"));

        const observer = new ResizeObserver(drawHours);
        observer.observe(find("hours"));
        const timer = setInterval(() => {
            if (!page.isConnected) {
                // page was left by instant navigation
                clearInterval(timer);
                observer.disconnect();
            } else if (!document.hidden) {
                update();
            }
        }, UPDATE_INTERVAL);
    }
    start();
})();
