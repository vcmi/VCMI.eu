/* Graph of the dependencies between mods. Data is created by src/build_mod_graph.py */
(function () {
    const NS = "http://www.w3.org/2000/svg";
    const FONT_SIZE = 14;
    const root = document.querySelector(".mod-graph");
    if (!root)
        return;
    const { nodes, links } = JSON.parse(document.getElementById("mod-graph-data").textContent);
    const allNodes = nodes;
    const svg = root.querySelector(".mod-graph__svg");
    const info = root.querySelector(".mod-graph__info");
    const cards = [...document.querySelectorAll(".mod-relations__card")];
    const search = root.querySelector("input[type=search]");

    nodes.forEach((node, i) => {
        node.index = i;
        node.links = [];
        node.requiredBy = 0;
    });
    for (const link of links) {
        nodes[link.s].links.push(link);
        nodes[link.t].links.push(link);
        if (link.k === "requires")
            nodes[link.t].requiredBy++;
    }

    function create(name, attributes, parent) {
        const element = document.createElementNS(NS, name);
        for (const [key, value] of Object.entries(attributes))
            element.setAttribute(key, value);
        parent?.append(element);
        return element;
    }

    /** Force-directed layout. Starts from the same positions on every visit, so the graph always looks the same */
    function layout(nodes, links) {
        const STEPS = 600;
        nodes.forEach(node => {
            const angle = node.index * 2.39996;
            const distance = 30 * Math.sqrt(node.index + 1);
            node.x = distance * Math.cos(angle);
            node.y = distance * Math.sin(angle);
            node.radius = 6 + 3 * Math.sqrt(node.requiredBy);
        });
        for (let step = 0; step < STEPS; step++) {
            const alpha = 1 - step / STEPS;
            for (const node of nodes) {
                node.vx = 0;
                node.vy = 0;
            }
            for (let i = 0; i < nodes.length; i++) {
                for (let j = i + 1; j < nodes.length; j++) {
                    const a = nodes[i];
                    const b = nodes[j];
                    const dx = b.x - a.x;
                    const dy = b.y - a.y;
                    const distance = Math.max(Math.hypot(dx, dy), 1);
                    const force = 12000 / (distance * distance);
                    a.vx -= dx / distance * force;
                    a.vy -= dy / distance * force;
                    b.vx += dx / distance * force;
                    b.vy += dy / distance * force;
                }
            }
            for (const link of links) {
                const a = allNodes[link.s];
                const b = allNodes[link.t];
                const dx = b.x - a.x;
                const dy = b.y - a.y;
                const distance = Math.max(Math.hypot(dx, dy), 1);
                const force = (distance - (link.k === "conflicts" ? 200 : 150)) * 0.04;
                a.vx += dx / distance * force;
                a.vy += dy / distance * force;
                b.vx -= dx / distance * force;
                b.vy -= dy / distance * force;
            }
            for (const node of nodes) {
                // wider than high, like the screen
                node.vx -= node.x * 0.006;
                node.vy -= node.y * 0.014;
                const speed = Math.hypot(node.vx, node.vy);
                const limit = 30 * alpha + 1;
                const scale = speed > limit ? limit / speed : 1;
                node.x += node.vx * scale;
                node.y += node.vy * scale;
            }
        }
        separateLabels(nodes);
    }

    /** Moves nodes apart until their labels, which are right of the circle, do not overlap */
    function separateLabels(nodes) {
        const boxes = nodes.map(node => ({ node, width: node.radius * 2 + 8 + node.name.length * FONT_SIZE * 0.55, height: Math.max(node.radius * 2, FONT_SIZE * 1.5) }));
        for (let step = 0; step < 300; step++) {
            let moved = false;
            for (let i = 0; i < boxes.length; i++) {
                for (let j = i + 1; j < boxes.length; j++) {
                    const a = boxes[i];
                    const b = boxes[j];
                    const ax = a.node.x - a.node.radius;
                    const bx = b.node.x - b.node.radius;
                    const overlapX = Math.min(ax + a.width, bx + b.width) - Math.max(ax, bx);
                    const overlapY = Math.min(a.node.y + a.height / 2, b.node.y + b.height / 2) - Math.max(a.node.y - a.height / 2, b.node.y - b.height / 2);
                    if (overlapX <= 0 || overlapY <= 0)
                        continue;
                    moved = true;
                    // the smaller overlap is resolved, which needs the shorter move
                    if (overlapY < overlapX) {
                        const shift = (overlapY / 2 + 1) * (a.node.y < b.node.y || (a.node.y === b.node.y && i < j) ? 1 : -1);
                        a.node.y -= shift;
                        b.node.y += shift;
                    } else {
                        const shift = (overlapX / 2 + 1) * (ax < bx ? 1 : -1);
                        a.node.x -= shift;
                        b.node.x += shift;
                    }
                }
            }
            if (!moved)
                break;
        }
    }

    /** Several relations between the same two mods are drawn as separate curves */
    function getCurvature(link) {
        const pair = links.filter(x => Math.min(x.s, x.t) === Math.min(link.s, link.t) && Math.max(x.s, x.t) === Math.max(link.s, link.t));
        const offset = pair.indexOf(link) - (pair.length - 1) / 2;
        return offset * 40 * (link.s < link.t ? 1 : -1);
    }

    function getPath(link) {
        const a = nodes[link.s];
        const b = nodes[link.t];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distance = Math.max(Math.hypot(dx, dy), 1);
        const curvature = getCurvature(link);
        const cx = (a.x + b.x) / 2 - dy / distance * curvature;
        const cy = (a.y + b.y) / 2 + dx / distance * curvature;
        // the line ends at the border of the circle, so that the arrow is visible
        const ex = cx - b.x;
        const ey = cy - b.y;
        const length = Math.max(Math.hypot(ex, ey), 1);
        const gap = b.radius + (link.k === "conflicts" ? 2 : 5);
        return `M${a.x.toFixed(1)},${a.y.toFixed(1)} Q${cx.toFixed(1)},${cy.toFixed(1)} ${(b.x + ex / length * gap).toFixed(1)},${(b.y + ey / length * gap).toFixed(1)}`;
    }

    function draw() {
        const defs = create("defs", {}, svg);
        for (const kind of ["requires", "optional"]) {
            const marker = create("marker", { id: "mod-graph-arrow-" + kind, viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" }, defs);
            create("path", { d: "M0,0 L10,5 L0,10 z", class: "mod-graph__arrow--" + kind }, marker);
        }
        const linkGroup = create("g", { class: "mod-graph__links" }, svg);
        for (const link of links) {
            link.element = create("path", { d: getPath(link), class: "mod-graph__link mod-graph__link--" + link.k }, linkGroup);
            if (link.k !== "conflicts")
                link.element.setAttribute("marker-end", `url(#mod-graph-arrow-${link.k})`);
        }
        const nodeGroup = create("g", { class: "mod-graph__nodes" }, svg);
        for (const node of nodes) {
            node.element = create("g", { class: "mod-graph__node" + (node.requiredBy ? " mod-graph__node--required" : "") + (node.missing ? " mod-graph__node--missing" : "") + (node.url ? " mod-graph__node--link" : ""), tabindex: 0 }, nodeGroup);
            if (node.url) {
                // links of the theme would be changed by its scripts, which do not support links in SVG
                node.element.setAttribute("role", "link");
                const open = () => location.assign("../" + node.url.split("/").map(encodeURIComponent).join("/"));
                node.element.addEventListener("click", open);
                node.element.addEventListener("keydown", event => {
                    if (event.key === "Enter")
                        open();
                });
            }
            create("circle", { cx: node.x.toFixed(1), cy: node.y.toFixed(1), r: node.radius.toFixed(1) }, node.element);
            const label = create("text", { x: (node.x + node.radius + 4).toFixed(1), y: (node.y + FONT_SIZE * 0.35).toFixed(1) }, node.element);
            label.textContent = node.name;
            for (const type of ["pointerenter", "focusin"])
                node.element.addEventListener(type, () => highlight(node));
            for (const type of ["pointerleave", "focusout"])
                node.element.addEventListener(type, () => highlight(null));
        }

        const box = svg.getBBox();
        const margin = 20;
        svg.setAttribute("viewBox", `${(box.x - margin).toFixed(0)} ${(box.y - margin).toFixed(0)} ${(box.width + 2 * margin).toFixed(0)} ${(box.height + 2 * margin).toFixed(0)}`);
        svg.style.setProperty("--graph-width", (box.width + 2 * margin).toFixed(0) + "px");
    }

    /** Returns number of related mods by relation, e.g. "requires 2 · required by 9" */
    function describe(node) {
        const count = (kind, isOutgoing) => node.links.filter(x => x.k === kind && (nodes[x.s] === node) === isOutgoing).length;
        const parts = [
            ["requires", count("requires", true)], ["required by", count("requires", false)],
            ["uses", count("optional", true)], ["used by", count("optional", false)],
            ["conflicts with", count("conflicts", true) + count("conflicts", false)]
        ];
        return parts.filter(x => x[1]).map(([label, value]) => `${label} ${value}`).join(" · ");
    }

    function highlight(node) {
        svg.classList.toggle("mod-graph__svg--focus", !!node);
        const related = new Set(node ? [node, ...node.links.filter(isShown).flatMap(x => [nodes[x.s], nodes[x.t]])] : []);
        for (const other of nodes)
            other.element.classList.toggle("is-related", related.has(other));
        for (const link of links)
            link.element.classList.toggle("is-related", !!node && (nodes[link.s] === node || nodes[link.t] === node));
        if (!node) {
            info.textContent = info.dataset.hint;
            return;
        }
        const title = document.createElement("strong");
        title.textContent = node.name + (node.missing ? " (not in the repository)" : "") + ": ";
        info.replaceChildren(title, describe(node));
    }

    function isShown(link) {
        return root.querySelector(`.mod-graph__legend input[value=${link.k}]`).checked;
    }

    function filter() {
        const hideUnrelated = root.querySelector(".mod-graph__unrelated input").checked;
        for (const link of links)
            link.element.classList.toggle("is-hidden", !isShown(link));
        for (const node of nodes)
            node.element.classList.toggle("is-hidden", hideUnrelated && !node.links.some(isShown));
        const words = search.value.trim().toLowerCase();
        svg.classList.toggle("mod-graph__svg--search", !!words);
        for (const node of nodes)
            node.element.classList.toggle("is-match", !!words && node.name.toLowerCase().includes(words));
        let visible = 0;
        for (const card of cards) {
            card.hidden = !!words && !card.dataset.names.includes(words);
            visible += !card.hidden;
        }
        document.querySelector(".mod-relations__empty").hidden = visible > 0;
    }

    layout(nodes, links);
    draw();
    for (const input of root.querySelectorAll(".mod-graph__toolbar input[type=checkbox]"))
        input.addEventListener("change", filter);
    search.addEventListener("input", filter);
    filter();
})();
