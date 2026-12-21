/*
 * Draws 3D model of the VCMI shield with WebGL 2, at the place of the image that is only shown as fallback.
 * The model is created by tools/build_shield.py
 */
(function () {
    const CAMERA_DISTANCE = 4;
    const MODEL_SCALE = 1.04; // visible size of the model relative to the fallback image
    const EMBER_COUNT = 80;

    const MODEL_VERTEX_SHADER = `#version 300 es
        in vec3 POSITION;
        in vec3 NORMAL;
        in vec2 TEXCOORD_0;
        uniform mat3 rotation;
        uniform vec2 center; // of the shield in clip space
        uniform vec2 scale; // from model units to clip space
        uniform float distance;
        out vec3 worldPosition;
        out vec3 worldNormal;
        out vec2 uv;

        void main() {
            worldPosition = rotation * POSITION;
            worldNormal = rotation * NORMAL;
            uv = TEXCOORD_0;
            float w = (distance - worldPosition.z) / distance;
            gl_Position = vec4(worldPosition.xy * scale + center * w, -worldPosition.z * .5 * w, w);
        }`;

    // Metallic-roughness material, lit by a virtual studio with three soft lights that are visible in reflections
    const MODEL_FRAGMENT_SHADER = `#version 300 es
        precision highp float;
        in vec3 worldPosition;
        in vec3 worldNormal;
        in vec2 uv;
        uniform sampler2D colorMap;
        uniform sampler2D surfaceMap; // occlusion, roughness, metallic
        uniform float distance;
        uniform float opacity;
        uniform float sweep; // position of the highlight that moves over the metal
        out vec4 result;

        float softLight(vec3 direction, vec3 light, float size, float blur) {
            return smoothstep(size - blur, size + blur, dot(direction, normalize(light)));
        }

        vec3 studio(vec3 d, float roughness) {
            float blur = .06 + roughness * .55;
            vec3 color = mix(vec3(.12, .12, .13), vec3(.74, .74, .76), smoothstep(-.8, .8, d.y));
            color += vec3(2.5, 2.4, 2.25) * softLight(d, vec3(-.6, .6, .9), .8, blur);
            color += vec3(1.45, 1.38, 1.28) * softLight(d, vec3(.95, -.05, .25), .84, blur);
            color += vec3(.5, .58, .75) * softLight(d, vec3(-.9, -.35, .2), .86, blur);
            return color;
        }

        void main() {
            vec3 normal = normalize(worldNormal);
            vec3 view = normalize(vec3(0, 0, distance) - worldPosition);
            if (dot(normal, view) < 0.)
                normal = reflect(normal, view);

            vec3 color = texture(colorMap, uv).rgb;
            vec3 surface = texture(surfaceMap, uv).rgb;
            float occlusion = surface.r;
            float roughness = clamp(surface.g, .12, 1.);
            float metallic = surface.b;

            vec3 reflectance = mix(vec3(.04), color, metallic);
            float facing = max(dot(normal, view), 0.);
            vec3 fresnel = reflectance + (max(vec3(1. - roughness), reflectance) - reflectance) * pow(1. - facing, 5.);

            vec3 diffuse = color * (1. - metallic) * studio(normal, 1.) * 1.02;
            vec3 specular = studio(reflect(-view, normal), roughness) * fresnel;
            float band = worldPosition.x + worldPosition.y * .45 - sweep;
            specular += fresnel * exp(-band * band * 260.) * 1.5;

            vec3 light = (diffuse + specular) * mix(.3, 1., occlusion);
            light = light / (1. + light * .16); // softens highlights
            result = vec4(pow(light, vec3(1. / 2.2)) * opacity, opacity);
        }`;

    const EMBER_VERTEX_SHADER = `#version 300 es
        in vec4 seed;
        uniform float time;
        uniform float pixelRatio;
        out float brightness;

        void main() {
            float age = fract(time * mix(.025, .07, seed.z) + seed.w);
            float x = seed.x * 2. - 1. + sin(time * .4 + seed.w * 40.) * .03 + (age - .5) * .12;
            gl_Position = vec4(x, age * 2.3 - 1.15, 0, 1);
            gl_PointSize = mix(3., 9., seed.y * seed.y) * pixelRatio;
            brightness = sin(age * 3.1416) * mix(.35, 1., .5 + .5 * sin(time * 2. + seed.w * 60.));
        }`;

    const EMBER_FRAGMENT_SHADER = `#version 300 es
        precision mediump float;
        in float brightness;
        out vec4 result;

        void main() {
            float glow = pow(max(0., 1. - length(gl_PointCoord - .5) * 2.), 2.);
            result = vec4(vec3(1., .62, .22) * glow * brightness, 0.);
        }`;

    /** Returns contents of a binary glTF file */
    function parseModel(data) {
        const view = new DataView(data);
        const jsonSize = view.getUint32(12, true);
        const gltf = JSON.parse(new TextDecoder().decode(new Uint8Array(data, 20, jsonSize)));
        const getBytes = index => {
            const { byteOffset = 0, byteLength } = gltf.bufferViews[index];
            return new Uint8Array(data, 28 + jsonSize + byteOffset, byteLength);
        };
        return { gltf, getBytes };
    }

    function createProgram(gl, vertexSource, fragmentSource) {
        const program = gl.createProgram();
        for (const [type, source] of [[gl.VERTEX_SHADER, vertexSource], [gl.FRAGMENT_SHADER, fragmentSource]]) {
            const shader = gl.createShader(type);
            gl.shaderSource(shader, source);
            gl.compileShader(shader);
            gl.attachShader(program, shader);
        }
        gl.linkProgram(program);
        if (!gl.getProgramParameter(program, gl.LINK_STATUS))
            throw new Error(gl.getProgramInfoLog(program) || gl.getAttachedShaders(program).map(x => gl.getShaderInfoLog(x)).join());

        const uniforms = {};
        for (let i = 0; i < gl.getProgramParameter(program, gl.ACTIVE_UNIFORMS); i++) {
            const { name } = gl.getActiveUniform(program, i);
            uniforms[name] = gl.getUniformLocation(program, name);
        }
        return { program, uniforms };
    }

    function createBuffer(gl, target, data) {
        gl.bindBuffer(target, gl.createBuffer());
        gl.bufferData(target, data, gl.STATIC_DRAW);
    }

    async function createTexture(gl, bytes, mimeType, format) {
        const image = await createImageBitmap(new Blob([bytes], { type: mimeType }), { colorSpaceConversion: "none", premultiplyAlpha: "none" });
        const texture = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.texImage2D(gl.TEXTURE_2D, 0, format, gl.RGBA, gl.UNSIGNED_BYTE, image);
        gl.generateMipmap(gl.TEXTURE_2D);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
        const anisotropy = gl.getExtension("EXT_texture_filter_anisotropic");
        if (anisotropy)
            gl.texParameteri(gl.TEXTURE_2D, anisotropy.TEXTURE_MAX_ANISOTROPY_EXT, 4);
        image.close();
        return texture;
    }

    async function createShield(gl, data) {
        const { gltf, getBytes } = parseModel(data);
        const { program, uniforms } = createProgram(gl, MODEL_VERTEX_SHADER, MODEL_FRAGMENT_SHADER);
        const primitive = gltf.meshes[0].primitives[0];
        const vertices = gl.createVertexArray();
        gl.bindVertexArray(vertices);

        for (const [name, index] of Object.entries(primitive.attributes)) {
            const location = gl.getAttribLocation(program, name);
            if (location < 0)
                continue;
            const accessor = gltf.accessors[index];
            const size = { VEC2: 2, VEC3: 3, VEC4: 4 }[accessor.type];
            createBuffer(gl, gl.ARRAY_BUFFER, getBytes(accessor.bufferView));
            gl.enableVertexAttribArray(location);
            gl.vertexAttribPointer(location, size, accessor.componentType, accessor.normalized || false, gltf.bufferViews[accessor.bufferView].byteStride || 0, accessor.byteOffset || 0);
        }
        const indices = gltf.accessors[primitive.indices];
        createBuffer(gl, gl.ELEMENT_ARRAY_BUFFER, getBytes(indices.bufferView));
        gl.bindVertexArray(null);

        const loadTexture = (reference, format) => {
            const texture = gltf.textures[reference.index];
            const image = gltf.images[texture.extensions?.EXT_texture_webp?.source ?? texture.source];
            return createTexture(gl, getBytes(image.bufferView), image.mimeType, format);
        };
        const { baseColorTexture, metallicRoughnessTexture } = gltf.materials[primitive.material].pbrMetallicRoughness;
        const colorMap = await loadTexture(baseColorTexture, gl.SRGB8_ALPHA8);
        const surfaceMap = await loadTexture(metallicRoughnessTexture, gl.RGBA8);

        return ({ rotation, center, scale, opacity, sweep }) => {
            gl.useProgram(program);
            gl.bindVertexArray(vertices);
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D, colorMap);
            gl.activeTexture(gl.TEXTURE1);
            gl.bindTexture(gl.TEXTURE_2D, surfaceMap);
            gl.uniform1i(uniforms.colorMap, 0);
            gl.uniform1i(uniforms.surfaceMap, 1);
            gl.uniformMatrix3fv(uniforms.rotation, false, rotation);
            gl.uniform2fv(uniforms.center, center);
            gl.uniform2fv(uniforms.scale, scale);
            gl.uniform1f(uniforms.distance, CAMERA_DISTANCE);
            gl.uniform1f(uniforms.opacity, opacity);
            gl.uniform1f(uniforms.sweep, sweep);
            gl.enable(gl.DEPTH_TEST);
            gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
            gl.drawElements(gl.TRIANGLES, indices.count, indices.componentType, 0);
        };
    }

    function createEmbers(gl) {
        const { program, uniforms } = createProgram(gl, EMBER_VERTEX_SHADER, EMBER_FRAGMENT_SHADER);
        const vertices = gl.createVertexArray();
        const location = gl.getAttribLocation(program, "seed");
        gl.bindVertexArray(vertices);
        createBuffer(gl, gl.ARRAY_BUFFER, Float32Array.from({ length: EMBER_COUNT * 4 }, Math.random));
        gl.enableVertexAttribArray(location);
        gl.vertexAttribPointer(location, 4, gl.FLOAT, false, 0, 0);
        gl.bindVertexArray(null);

        return (time, pixelRatio) => {
            gl.useProgram(program);
            gl.bindVertexArray(vertices);
            gl.uniform1f(uniforms.time, time);
            gl.uniform1f(uniforms.pixelRatio, pixelRatio);
            gl.disable(gl.DEPTH_TEST);
            gl.blendFunc(gl.ONE, gl.ONE);
            gl.drawArrays(gl.POINTS, 0, EMBER_COUNT);
        };
    }

    /** Returns column-major matrix that rotates around vertical axis first */
    function createRotation(yaw, pitch) {
        const [sy, cy, sp, cp] = [Math.sin(yaw), Math.cos(yaw), Math.sin(pitch), Math.cos(pitch)];
        return [cy, sp * sy, -cp * sy, 0, cp, sp, sy, -sp * cy, cp * cy];
    }

    /**
     * Calls the function when the device is tilted, with values between -1 and 1 as for position of the pointer.
     * Does nothing on devices without sensor, and on iOS, which would show a permission dialog
     */
    function trackTilt(callback, signal) {
        const RANGE = 25 * Math.PI / 180;
        const ADAPTATION_TIME = 4; // in seconds, until the way in which the device is held is considered as neutral
        const limit = value => Math.max(-1, Math.min(1, value));
        let neutral = null;
        let previousTime = 0;

        addEventListener("deviceorientation", event => {
            if (event.beta === null || event.gamma === null)
                return;
            const beta = event.beta * Math.PI / 180;
            const gamma = event.gamma * Math.PI / 180;
            const angle = (screen.orientation?.angle || 0) * Math.PI / 180;

            // direction to the sky, relative to the device and then to the screen. Unlike the angles, it has no jumps
            const deviceX = -Math.cos(beta) * Math.sin(gamma);
            const deviceY = Math.sin(beta);
            const x = deviceX * Math.cos(angle) - deviceY * Math.sin(angle);
            const y = deviceX * Math.sin(angle) + deviceY * Math.cos(angle);
            const z = Math.cos(beta) * Math.cos(gamma);
            const roll = Math.asin(limit(-x));
            const pitch = Math.atan2(y, z);

            neutral ??= { roll, pitch };
            const elapsed = previousTime ? (event.timeStamp - previousTime) / 1000 : 0;
            previousTime = event.timeStamp;
            const strength = 1 - Math.exp(-elapsed / ADAPTATION_TIME);
            neutral.roll += (roll - neutral.roll) * strength;
            neutral.pitch += (pitch - neutral.pitch) * strength;

            // the shield keeps its direction while the screen is tilted, as if it was behind a window
            callback(limit((neutral.roll - roll) / RANGE), limit((neutral.pitch - pitch) / RANGE));
        }, { signal });
    }

    /** Tracks rotation of the shield: it turns towards the pointer or with the device, and can be spun by dragging */
    function createMotion(hero, handle, signal) {
        const pointer = { x: 0, y: 0 };
        const state = { yaw: -4.2, pitch: .25, speed: 0 };
        let dragStart = null;

        hero.addEventListener("pointermove", event => {
            if (dragStart !== null) {
                state.speed = (event.clientX - dragStart) * .01;
                state.yaw += state.speed;
                dragStart = event.clientX;
            } else if (event.pointerType === "mouse") {
                const bounds = hero.getBoundingClientRect();
                pointer.x = (event.clientX - bounds.left) / bounds.width * 2 - 1;
                pointer.y = (event.clientY - bounds.top) / bounds.height * 2 - 1;
            }
        }, { signal });
        hero.addEventListener("pointerleave", () => { pointer.x = pointer.y = 0; }, { signal });
        trackTilt((x, y) => {
            pointer.x = x;
            pointer.y = y;
        }, signal);
        handle.addEventListener("pointerdown", event => {
            dragStart = event.clientX;
            handle.setPointerCapture(event.pointerId);
        }, { signal });
        for (const type of ["pointerup", "pointercancel"])
            handle.addEventListener(type, () => { dragStart = null; }, { signal });

        return (time, elapsed) => {
            if (dragStart === null) {
                state.yaw += state.speed * elapsed * 60;
                state.speed *= Math.exp(-elapsed * 2.5);

                // returns to the closest orientation in which the front is visible
                const target = pointer.x * .45 + Math.sin(time * .6) * .16;
                const fullTurns = Math.round((state.yaw - target) / (2 * Math.PI)) * 2 * Math.PI;
                const strength = 1 - Math.exp(-elapsed * (Math.abs(state.speed) > .01 ? 0 : 2.4));
                state.yaw += (target + fullTurns - state.yaw) * strength;
            }
            state.pitch += (pointer.y * .22 + Math.sin(time * .45) * .05 - state.pitch) * (1 - Math.exp(-elapsed * 3));
            return createRotation(state.yaw, state.pitch);
        };
    }

    /** Loads an image again that could not be loaded, e.g. while the device was offline */
    function retryImage(image) {
        if (!document.hidden && image.complete && !image.naturalWidth)
            image.src = image.src;
    }

    /** Returns false if the model can not be shown */
    async function start(hero) {
        const canvas = hero.querySelector("canvas");
        const handle = hero.querySelector(".home-hero__shield");
        const image = handle.querySelector("img");
        const isStatic = matchMedia("(prefers-reduced-motion: reduce)").matches;
        if (isStatic || navigator.connection?.saveData)
            return false;

        const gl = canvas.getContext("webgl2", { alpha: true, antialias: true, premultipliedAlpha: true, failIfMajorPerformanceCaveat: true });
        if (!gl)
            return false;

        const response = await fetch(canvas.dataset.model);
        if (!response.ok)
            throw new Error("status " + response.status);
        const model = await response.arrayBuffer();
        let drawShield = await createShield(gl, model);
        let drawEmbers = createEmbers(gl);
        if (!canvas.isConnected) {
            gl.getExtension("WEBGL_lose_context")?.loseContext();
            return true;
        }

        const controller = new AbortController();
        const rotate = createMotion(hero, handle, controller.signal);
        let isVisible = true;
        let isLost = false;
        let isStopped = false;
        let navigation = null;
        let frame = 0;
        let previousTime = 0;
        let time = 0;

        function draw(now) {
            frame = 0;
            if (!canvas.isConnected) {
                // page was left by instant navigation
                stop();
                return;
            }
            const elapsed = previousTime ? Math.min(.05, (now - previousTime) / 1000) : 0;
            previousTime = now;
            time += elapsed;

            const bounds = canvas.getBoundingClientRect();
            const target = image.getBoundingClientRect();
            const pixelRatio = Math.min(2, devicePixelRatio || 1);
            const width = Math.round(bounds.width * pixelRatio);
            const height = Math.round(bounds.height * pixelRatio);
            if (canvas.width !== width || canvas.height !== height) {
                canvas.width = width;
                canvas.height = height;
            }

            const intro = 1 - (1 - Math.min(1, time / 1.6)) ** 3;
            const size = target.width * MODEL_SCALE * (.8 + .2 * intro);
            const hover = Math.sin(time * .9) * target.height * .01;

            gl.viewport(0, 0, width, height);
            gl.clearColor(0, 0, 0, 0);
            gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
            gl.enable(gl.BLEND);
            drawEmbers(time, pixelRatio);
            drawShield({
                rotation: rotate(time, elapsed),
                center: [
                    (target.left + target.width / 2 - bounds.left) / bounds.width * 2 - 1,
                    1 - (target.top + target.height / 2 + hover - bounds.top) / bounds.height * 2
                ],
                scale: [2 * size / bounds.width, 2 * size / bounds.height],
                opacity: Math.min(1, time / .5),
                sweep: (time % 7) * 1.1 - 1.2
            });
            hero.classList.add("home-hero--3d");
            schedule();
        }

        function schedule() {
            if (!frame && isVisible && !isLost && !document.hidden)
                frame = requestAnimationFrame(draw);
        }

        function resume() {
            previousTime = 0;
            schedule();
        }

        function stop() {
            if (isStopped)
                return;
            isStopped = true;
            cancelAnimationFrame(frame);
            controller.abort();
            observer.disconnect();
            navigation?.unsubscribe();
            hero.classList.remove("home-hero--3d");
            gl.getExtension("WEBGL_lose_context")?.loseContext();
        }

        const observer = new IntersectionObserver(([entry]) => {
            isVisible = entry.isIntersecting;
            resume();
        });
        observer.observe(canvas);
        // instant navigation also leaves the page while no frame is drawn, e.g. when the shield is scrolled out of view
        navigation = window.document$?.subscribe(() => {
            if (!canvas.isConnected)
                stop();
        });
        document.addEventListener("visibilitychange", () => {
            retryImage(image);
            resume();
        }, { signal: controller.signal });
        // Android takes the context of pages in the background, and restores it when they are shown again
        canvas.addEventListener("webglcontextlost", event => {
            event.preventDefault();
            isLost = true;
            cancelAnimationFrame(frame);
            frame = 0;
            hero.classList.remove("home-hero--3d");
            hero.classList.add("home-hero--image");
        }, { signal: controller.signal });
        canvas.addEventListener("webglcontextrestored", async () => {
            try {
                drawShield = await createShield(gl, model);
                drawEmbers = createEmbers(gl);
            } catch (error) {
                console.warn("Shield is shown as image:", error);
                stop();
                return;
            }
            isLost = false;
            hero.classList.remove("home-hero--image");
            resume();
        }, { signal: controller.signal });
        return true;
    }

    window.startShield = async hero => {
        let isShown = false;
        try {
            isShown = await start(hero);
        } catch (error) {
            console.warn("Shield is shown as image:", error);
        }
        if (!isShown) {
            hero.classList.add("home-hero--image");
            const image = hero.querySelector(".home-hero__shield img");
            const onVisible = () => {
                if (image.isConnected)
                    retryImage(image);
                else
                    document.removeEventListener("visibilitychange", onVisible);
            };
            document.addEventListener("visibilitychange", onVisible);
        }
    };
})();
