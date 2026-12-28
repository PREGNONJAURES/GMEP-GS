const THREE_MODULE_URL = "https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js";
const CHART_MODULE_URL = "https://cdn.jsdelivr.net/npm/chart.js@4.4.7/+esm";

function createChip(THREE, parent) {
    const bodyMaterial = new THREE.MeshStandardMaterial({
        color: 0x0b1c48,
        metalness: 0.78,
        roughness: 0.25,
        emissive: 0x063b79,
        emissiveIntensity: 0.58,
    });
    const body = new THREE.Mesh(new THREE.BoxGeometry(2.35, 1.8, 0.42), bodyMaterial);
    body.position.y = 0.24;
    parent.add(body);

    const edge = new THREE.LineSegments(
        new THREE.EdgesGeometry(body.geometry),
        new THREE.LineBasicMaterial({ color: 0x48ceff, transparent: true, opacity: 0.88 })
    );
    edge.position.copy(body.position);
    parent.add(edge);

    const face = new THREE.Mesh(
        new THREE.BoxGeometry(1.95, 1.38, 0.035),
        new THREE.MeshStandardMaterial({
            color: 0x101f51,
            metalness: 0.5,
            roughness: 0.3,
            emissive: 0x164ba0,
            emissiveIntensity: 0.4,
        })
    );
    face.position.set(0, 0.24, 0.23);
    parent.add(face);

    const logoGeometry = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(-0.2, 0.24, 0.27),
        new THREE.Vector3(0.13, 0.24, 0.27),
        new THREE.Vector3(0.13, -0.02, 0.27),
        new THREE.Vector3(-0.02, -0.02, 0.27),
        new THREE.Vector3(-0.02, 0.12, 0.27),
        new THREE.Vector3(0.2, 0.12, 0.27),
        new THREE.Vector3(0.2, -0.24, 0.27),
        new THREE.Vector3(-0.2, -0.24, 0.27),
        new THREE.Vector3(-0.2, 0.24, 0.27),
    ]);
    parent.add(new THREE.Line(
        logoGeometry,
        new THREE.LineBasicMaterial({ color: 0x8beaff, transparent: true, opacity: 0.95 })
    ));

    const pinMaterial = new THREE.MeshStandardMaterial({
        color: 0x13b8ed,
        metalness: 0.72,
        roughness: 0.22,
        emissive: 0x007cab,
        emissiveIntensity: 0.75,
    });
    for (let index = 0; index < 8; index += 1) {
        const offset = -0.82 + index * 0.235;
        for (const direction of [-1, 1]) {
            const pin = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.065, 0.075), pinMaterial);
            pin.position.set(offset, 0.24 + direction * 0.94, 0.08);
            parent.add(pin);
            const sidePin = new THREE.Mesh(new THREE.BoxGeometry(0.065, 0.13, 0.075), pinMaterial);
            sidePin.position.set(direction * 1.23, 0.24 + offset, 0.08);
            parent.add(sidePin);
        }
    }
}

async function initializeCore() {
    const stage = document.querySelector(".core-stage");
    const canvas = document.getElementById("coreCanvas");
    if (!stage || !canvas) return;

    try {
        const THREE = await import(THREE_MODULE_URL);
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
        camera.position.set(0, 0.15, 7.3);

        const renderer = new THREE.WebGLRenderer({
            canvas,
            alpha: true,
            antialias: true,
            powerPreference: "low-power",
        });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.8));
        renderer.setClearColor(0x000000, 0);
        renderer.outputColorSpace = THREE.SRGBColorSpace;
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = 1.2;

        scene.add(new THREE.AmbientLight(0x9ebdff, 1.55));
        const cyanLight = new THREE.PointLight(0x00bfff, 18, 12);
        cyanLight.position.set(-2.2, 2.4, 3.5);
        scene.add(cyanLight);
        const violetLight = new THREE.PointLight(0x7a5cff, 21, 12);
        violetLight.position.set(2.1, -1.7, 2.8);
        scene.add(violetLight);

        const core = new THREE.Group();
        scene.add(core);
        createChip(THREE, core);

        const orbitMaterial = new THREE.MeshBasicMaterial({
            color: 0x00c8ff,
            transparent: true,
            opacity: 0.66,
        });
        const orbit = new THREE.Mesh(new THREE.TorusGeometry(2.12, 0.009, 8, 160), orbitMaterial);
        orbit.rotation.set(1.05, 0.12, -0.3);
        core.add(orbit);
        const orbitSecond = new THREE.Mesh(
            new THREE.TorusGeometry(1.95, 0.007, 8, 160),
            new THREE.MeshBasicMaterial({ color: 0x8b6cff, transparent: true, opacity: 0.58 })
        );
        orbitSecond.rotation.set(0.32, 1.12, 0.4);
        core.add(orbitSecond);

        const particleCount = 180;
        const particlePositions = new Float32Array(particleCount * 3);
        for (let index = 0; index < particleCount; index += 1) {
            const radius = 2.3 + Math.random() * 1.5;
            const angle = Math.random() * Math.PI * 2;
            particlePositions[index * 3] = Math.cos(angle) * radius;
            particlePositions[index * 3 + 1] = (Math.random() - 0.5) * 4.2;
            particlePositions[index * 3 + 2] = (Math.random() - 0.5) * 2.8;
        }
        const particleGeometry = new THREE.BufferGeometry();
        particleGeometry.setAttribute("position", new THREE.BufferAttribute(particlePositions, 3));
        const particles = new THREE.Points(
            particleGeometry,
            new THREE.PointsMaterial({
                color: 0x5bcfff,
                size: 0.025,
                transparent: true,
                opacity: 0.72,
                sizeAttenuation: true,
            })
        );
        scene.add(particles);

        const resize = () => {
            const bounds = stage.getBoundingClientRect();
            if (!bounds.width || !bounds.height) return;
            camera.aspect = bounds.width / bounds.height;
            camera.updateProjectionMatrix();
            renderer.setSize(bounds.width, bounds.height, false);
            core.position.x = bounds.width < 760 ? 0 : 2.1;
            core.position.y = bounds.width < 760 ? -1.35 : 0;
            particles.position.x = bounds.width < 760 ? 0 : 2.1;
        };
        const resizeObserver = new ResizeObserver(resize);
        resizeObserver.observe(stage);
        resize();

        const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        let isVisible = true;
        const visibilityObserver = new IntersectionObserver(([entry]) => {
            isVisible = entry.isIntersecting;
        });
        visibilityObserver.observe(stage);
        const clock = new THREE.Clock();
        let frameId;
        const render = () => {
            frameId = window.requestAnimationFrame(render);
            if (!isVisible) return;
            const time = clock.getElapsedTime();
            if (!reduceMotion) {
                core.rotation.y = Math.sin(time * 0.42) * 0.12;
                core.rotation.x = Math.sin(time * 0.31) * 0.055;
                core.position.y = Math.sin(time * 0.7) * 0.075;
                orbit.rotation.z += 0.0015;
                orbitSecond.rotation.z -= 0.0011;
                cyanLight.position.x = -2.2 + Math.sin(time * 0.55) * 0.3;
            }
            renderer.render(scene, camera);
        };
        render();
        stage.classList.add("is-rendered");

        window.addEventListener("pagehide", () => {
            window.cancelAnimationFrame(frameId);
            resizeObserver.disconnect();
            visibilityObserver.disconnect();
            renderer.dispose();
            scene.traverse((object) => {
                object.geometry?.dispose();
                if (Array.isArray(object.material)) object.material.forEach((material) => material.dispose());
                else object.material?.dispose();
            });
        }, { once: true });
    } catch (error) {
        console.error("Le noyau 3D GMEP GS n’a pas pu être initialisé ; l’illustration de secours reste affichée.", error);
    }
}

async function initializeOverviewChart() {
    const canvas = document.getElementById("overviewChart");
    if (!canvas) return;

    try {
        const chartModule = await import(CHART_MODULE_URL);
        const Chart = chartModule.Chart || chartModule.default;
        if (typeof Chart !== "function") {
            throw new Error("Chart.js n’a pas exposé son constructeur.");
        }
        const context = canvas.getContext("2d");
        if (!context) throw new Error("Le contexte graphique n’est pas disponible.");
        const gradient = context.createLinearGradient(0, 0, 0, 170);
        gradient.addColorStop(0, "rgba(0, 191, 255, 0.3)");
        gradient.addColorStop(1, "rgba(0, 191, 255, 0)");

        new Chart(context, {
            type: "line",
            data: {
                labels: ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil"],
                datasets: [{
                    label: "Activité (exemple visuel)",
                    data: [24, 33, 29, 46, 41, 58, 65],
                    borderColor: "#45caff",
                    backgroundColor: gradient,
                    borderWidth: 2,
                    pointRadius: 0,
                    pointHoverRadius: 4,
                    pointHoverBackgroundColor: "#00ffd5",
                    tension: 0.42,
                    fill: true,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: window.matchMedia("(prefers-reduced-motion: reduce)").matches
                    ? false
                    : { duration: 850 },
                plugins: {
                    legend: { display: false },
                    tooltip: { enabled: false },
                },
                scales: {
                    x: {
                        grid: { display: false },
                        border: { display: false },
                        ticks: { color: "#65809e", maxTicksLimit: 7, font: { size: 9 } },
                    },
                    y: {
                        display: false,
                        grid: { color: "rgba(133, 171, 216, .09)" },
                        border: { display: false },
                    },
                },
            },
        });
    } catch (error) {
        console.error("Le graphique d’aperçu Chart.js n’a pas pu être initialisé.", error);
    }
}

function initializeModuleCards() {
    const cards = document.querySelectorAll(".module-float-grid [data-float-card]");
    if (!cards.length) return;

    for (const card of cards) {
        card.tabIndex = 0;
        card.setAttribute("role", "link");

        const activateCard = () => {
            if (document.getElementById("dashboardSection") && !document.getElementById("dashboardSection").hidden) {
                const sectionMap = {
                    accounting: "accountingSection",
                    finance: "accountingSection",
                    "human-resources": "recruitmentSection",
                    jobs: "recruitmentSection",
                    clients: "clientsSection",
                    suppliers: "purchasesSection",
                    purchases: "purchasesSection",
                    sales: "clientsSection",
                    stock: "accountingSection",
                    production: "productionSection",
                    maintenance: "maintenanceSection",
                    reporting: "reportingSection",
                };
                const target = document.getElementById(sectionMap[card.dataset.module] || "dashboardSection");
                target?.scrollIntoView({ behavior: "smooth", block: "start" });
                return;
            }
            window.location.hash = "#loginSection";
        };

        card.addEventListener("click", activateCard);
        card.addEventListener("keydown", (event) => {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                activateCard();
            }
        });

        if (window.matchMedia("(pointer: fine)").matches) {
            card.addEventListener("pointermove", (event) => {
                const bounds = card.getBoundingClientRect();
                const x = (event.clientX - bounds.left) / bounds.width - 0.5;
                const y = (event.clientY - bounds.top) / bounds.height - 0.5;
                card.style.setProperty("--tilt-x", `${(-y * 7).toFixed(2)}deg`);
                card.style.setProperty("--tilt-y", `${(x * 9).toFixed(2)}deg`);
            });
            card.addEventListener("pointerleave", () => {
                card.style.setProperty("--tilt-x", "0deg");
                card.style.setProperty("--tilt-y", "0deg");
            });
        }

        const splineUrl = card.dataset.splineUrl?.trim();
        if (!splineUrl) continue;

        const loadSpline = () => {
            if (card.querySelector(".module-spline-canvas")) return;
            const scene = document.createElement("div");
            scene.className = "module-spline-canvas";
            const iframe = document.createElement("iframe");
            iframe.title = `Illustration 3D Spline — ${card.querySelector("strong")?.textContent || "module"}`;
            iframe.loading = "lazy";
            iframe.allow = "fullscreen";
            iframe.src = splineUrl;
            scene.append(iframe);
            card.append(scene);
            iframe.addEventListener("load", () => {
                scene.classList.add("is-loaded");
            }, { once: true });
        };

        if ("IntersectionObserver" in window) {
            const observer = new IntersectionObserver(([entry]) => {
                if (!entry.isIntersecting) return;
                loadSpline();
                observer.disconnect();
            }, { rootMargin: "120px" });
            observer.observe(card);
        } else {
            loadSpline();
        }
    }
}

void initializeCore();
void initializeOverviewChart();
initializeModuleCards();
