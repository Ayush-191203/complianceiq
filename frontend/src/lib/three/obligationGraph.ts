/**
 * 3D obligation ↔ control graph. Layout comes from the backend (NetworkX spring layout, dim=3,
 * seeded), so the picture is deterministic. ~5 draw calls total:
 *   instanced spheres for sections / obligations / clauses, one glow point cloud, one line mesh.
 */
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import type { GraphPayload, Status } from '../types';

export interface ObligationGraphOptions {
	dark: boolean;
	mode: 'hero' | 'interactive';
	reducedMotion: boolean;
	labelEls?: Map<string, HTMLElement>;
	onSelect?: (id: string | null) => void;
	onHover?: (id: string | null, x: number, y: number) => void;
	onReady?: () => void;
}

export interface ObligationGraph {
	setTheme(dark: boolean): void;
	setFilter(statuses: Set<Status> | null): void;
	select(id: string | null): void;
	dispose(): void;
}

const STATUS_HEX: Record<string, { dark: number; light: number }> = {
	covered: { dark: 0x34d399, light: 0x059669 },
	partial: { dark: 0xfacc15, light: 0xca8a04 },
	gap: { dark: 0xfb923c, light: 0xea580c },
	conflict: { dark: 0xfb7185, light: 0xe11d48 },
	abstain: { dark: 0x94a3b8, light: 0x64748b }
};
const KIND = {
	regulation: { r: 0.2, dark: 0xa78bfa, light: 0x6d28d9 },
	policy: { r: 0.17, dark: 0x22d3ee, light: 0x0e7490 },
	section: { r: 0.1, dark: 0xc4b5fd, light: 0x7c3aed },
	obligation: { r: 0.085, dark: 0xffffff, light: 0x111111 },
	clause: { r: 0.075, dark: 0x67e8f9, light: 0x0891b2 }
};

function glowTexture(): THREE.Texture {
	const c = document.createElement('canvas');
	c.width = c.height = 64;
	const g = c.getContext('2d')!;
	const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
	grd.addColorStop(0, 'rgba(255,255,255,1)');
	grd.addColorStop(0.3, 'rgba(255,255,255,0.4)');
	grd.addColorStop(1, 'rgba(255,255,255,0)');
	g.fillStyle = grd;
	g.fillRect(0, 0, 64, 64);
	const t = new THREE.CanvasTexture(c);
	t.colorSpace = THREE.SRGBColorSpace;
	return t;
}

export function createObligationGraph(
	canvas: HTMLCanvasElement,
	data: GraphPayload,
	opts: ObligationGraphOptions
): ObligationGraph {
	let dark = opts.dark;
	const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
	renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
	renderer.toneMapping = THREE.ACESFilmicToneMapping;
	renderer.outputColorSpace = THREE.SRGBColorSpace;
	const scene = new THREE.Scene();
	const pmrem = new THREE.PMREMGenerator(renderer);
	const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
	scene.environment = envTex;
	const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 100);
	const world = new THREE.Group();
	scene.add(world, new THREE.AmbientLight(0xffffff, 1.6));
	const key = new THREE.PointLight(0x8f80ff, 25, 30);
	key.position.set(-4, 4, 6);
	scene.add(key);

	// ------------------------------------------------------------ data
	const SCALE = 3.4;
	const nodes = data.nodes.map((n) => ({ ...n, p: new THREE.Vector3(n.x * SCALE, n.y * SCALE, n.z * SCALE) }));
	const index = new Map(nodes.map((n, i) => [n.id, i]));
	const neighbors = new Map<string, Set<string>>();
	for (const l of data.links) {
		if (!neighbors.has(l.source)) neighbors.set(l.source, new Set());
		if (!neighbors.has(l.target)) neighbors.set(l.target, new Set());
		neighbors.get(l.source)!.add(l.target);
		neighbors.get(l.target)!.add(l.source);
	}

	const colorOf = (n: (typeof nodes)[number]) => {
		if (n.kind === 'obligation') return STATUS_HEX[n.status ?? 'abstain'][dark ? 'dark' : 'light'];
		return KIND[n.kind][dark ? 'dark' : 'light'];
	};

	// instanced spheres, one mesh per kind
	const meshes: Record<string, { mesh: THREE.InstancedMesh; ids: number[] }> = {};
	for (const kind of ['regulation', 'policy', 'section', 'obligation', 'clause'] as const) {
		const ids = nodes.map((n, i) => (n.kind === kind ? i : -1)).filter((i) => i >= 0);
		if (!ids.length) continue;
		const mesh = new THREE.InstancedMesh(
			new THREE.SphereGeometry(KIND[kind].r, 20, 20),
			new THREE.MeshLambertMaterial({}), // matte: keeps status colours saturated (glossy env reflections washed them out)
			ids.length
		);
		mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
		world.add(mesh);
		meshes[kind] = { mesh, ids };
	}

	// glow halos (1 draw call)
	const glowTex = glowTexture();
	const gGeo = new THREE.BufferGeometry();
	gGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(nodes.length * 3), 3));
	gGeo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(nodes.length * 4), 4));
	const gMat = new THREE.PointsMaterial({ map: glowTex, size: 0.6, vertexColors: true, transparent: true, depthWrite: false });
	const glows = new THREE.Points(gGeo, gMat);
	world.add(glows);

	// links (1 draw call, per-vertex RGBA)
	const lGeo = new THREE.BufferGeometry();
	const lPos = new Float32Array(data.links.length * 6);
	const lCol = new Float32Array(data.links.length * 8);
	data.links.forEach((l, k) => {
		const a = nodes[index.get(l.source)!].p;
		const b = nodes[index.get(l.target)!].p;
		lPos.set([a.x, a.y, a.z, b.x, b.y, b.z], k * 6);
	});
	lGeo.setAttribute('position', new THREE.BufferAttribute(lPos, 3));
	lGeo.setAttribute('color', new THREE.BufferAttribute(lCol, 4));
	const lines = new THREE.LineSegments(lGeo, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false }));
	world.add(lines);

	// ------------------------------------------------------------ state → visuals
	let filter: Set<Status> | null = null;
	let selected: string | null = null;
	let hovered: string | null = null;
	const m4 = new THREE.Matrix4();
	const col = new THREE.Color();

	function visible(n: (typeof nodes)[number]): boolean {
		if (!filter || n.kind === 'regulation' || n.kind === 'policy') return true;
		if (n.kind === 'obligation') return filter.has((n.status ?? 'abstain') as Status);
		// keep sections/clauses that touch a visible obligation
		return [...(neighbors.get(n.id) ?? [])].some((m) => {
			const o = nodes[index.get(m)!];
			return o.kind === 'obligation' && filter!.has((o.status ?? 'abstain') as Status);
		});
	}
	function emphasis(id: string): number {
		const focus = selected ?? hovered;
		if (!focus) return 1;
		if (id === focus) return 1.6;
		return neighbors.get(focus)?.has(id) ? 1.15 : 0.35;
	}

	function refresh() {
		const gp = gGeo.attributes.position as THREE.BufferAttribute;
		const gc = gGeo.attributes.color as THREE.BufferAttribute;
		for (const { mesh, ids } of Object.values(meshes)) {
			ids.forEach((ni, k) => {
				const n = nodes[ni];
				const vis = visible(n);
				const e = emphasis(n.id);
				const s = vis ? (e > 1 ? e : 1) : 0.0001;
				m4.makeScale(s, s, s).setPosition(n.p);
				mesh.setMatrixAt(k, m4);
				col.setHex(colorOf(n));
				if (e < 1) col.lerp(new THREE.Color(dark ? 0x22222e : 0xdcdce6), 0.6);
				mesh.setColorAt(k, col);
			});
			mesh.instanceMatrix.needsUpdate = true;
			if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
		}
		nodes.forEach((n, i) => {
			const vis = visible(n);
			const e = emphasis(n.id);
			gp.setXYZ(i, n.p.x, n.p.y, n.p.z);
			col.setHex(colorOf(n));
			const base = n.kind === 'obligation' ? (dark ? 0.55 : 0.35) : n.kind === 'regulation' || n.kind === 'policy' ? (dark ? 0.7 : 0.4) : dark ? 0.3 : 0.2;
			gc.setXYZW(i, col.r, col.g, col.b, vis ? Math.min(1, base * e) : 0);
		});
		gp.needsUpdate = gc.needsUpdate = true;
		const lc = lGeo.attributes.color as THREE.BufferAttribute;
		data.links.forEach((l, k) => {
			const a = nodes[index.get(l.source)!];
			const b = nodes[index.get(l.target)!];
			const ob = a.kind === 'obligation' ? a : b;
			col.setHex(colorOf(ob));
			const vis = visible(a) && visible(b);
			const focus = selected ?? hovered;
			const hot = focus && (l.source === focus || l.target === focus);
			const alpha = !vis ? 0 : hot ? 0.95 : focus ? 0.06 : dark ? 0.28 : 0.35;
			lc.setXYZW(k * 2, col.r, col.g, col.b, alpha);
			lc.setXYZW(k * 2 + 1, col.r, col.g, col.b, alpha);
		});
		lc.needsUpdate = true;
		gMat.blending = dark ? THREE.AdditiveBlending : THREE.NormalBlending;
		gMat.needsUpdate = true;
		renderer.toneMappingExposure = dark ? 1.05 : 0.95;
	}
	refresh();

	// ------------------------------------------------------------ camera + interaction
	let width = 1;
	let height = 1;
	let yaw = 0.6;
	let pitch = 0.25;
	let dist = 9;
	let targetYaw = yaw;
	let targetPitch = pitch;
	let targetDist = dist;
	let dragging = false;
	let lastX = 0;
	let lastY = 0;
	let idleSince = performance.now();
	const ray = new THREE.Raycaster();
	const ndc = new THREE.Vector2();

	function pick(ev: PointerEvent): string | null {
		const r = canvas.getBoundingClientRect();
		ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
		ray.setFromCamera(ndc, camera);
		const hits = ray.intersectObjects(Object.values(meshes).map((m) => m.mesh));
		for (const h of hits) {
			const entry = Object.values(meshes).find((m) => m.mesh === h.object);
			if (entry && h.instanceId != null) {
				const n = nodes[entry.ids[h.instanceId]];
				if (visible(n)) return n.id;
			}
		}
		return null;
	}

	const interactive = opts.mode === 'interactive';
	const onDown = (ev: PointerEvent) => {
		dragging = true;
		lastX = ev.clientX;
		lastY = ev.clientY;
		canvas.setPointerCapture(ev.pointerId);
	};
	let moved = 0;
	const onMove = (ev: PointerEvent) => {
		if (dragging) {
			const dx = ev.clientX - lastX;
			const dy = ev.clientY - lastY;
			moved += Math.abs(dx) + Math.abs(dy);
			targetYaw -= dx * 0.008;
			targetPitch = Math.max(-1.2, Math.min(1.2, targetPitch + dy * 0.006));
			lastX = ev.clientX;
			lastY = ev.clientY;
			idleSince = performance.now();
			return;
		}
		const id = pick(ev);
		if (id !== hovered) {
			hovered = id;
			canvas.style.cursor = id ? 'pointer' : 'grab';
			refresh();
		}
		opts.onHover?.(id, ev.offsetX, ev.offsetY);
	};
	const onUp = (ev: PointerEvent) => {
		dragging = false;
		if (moved < 6) {
			const id = pick(ev);
			selected = id;
			refresh();
			opts.onSelect?.(id);
		}
		moved = 0;
	};
	const onLeave = () => {
		hovered = null;
		opts.onHover?.(null, 0, 0);
		refresh();
	};
	const onWheel = (ev: WheelEvent) => {
		if (!(ev.ctrlKey || ev.metaKey)) return; // never hijack page scroll
		ev.preventDefault();
		targetDist = Math.max(4, Math.min(16, targetDist + ev.deltaY * 0.01));
	};
	if (interactive) {
		canvas.style.cursor = 'grab';
		canvas.style.touchAction = 'pan-y';
		canvas.addEventListener('pointerdown', onDown);
		canvas.addEventListener('pointermove', onMove);
		canvas.addEventListener('pointerup', onUp);
		canvas.addEventListener('pointerleave', onLeave);
		canvas.addEventListener('wheel', onWheel, { passive: false });
	}

	const tmp = new THREE.Vector3();
	function updateLabels() {
		if (!opts.labelEls) return;
		for (const [id, el] of opts.labelEls) {
			const i = index.get(id);
			if (i == null || !visible(nodes[i])) {
				el.style.opacity = '0';
				continue;
			}
			tmp.copy(nodes[i].p).applyMatrix4(world.matrixWorld).project(camera);
			el.style.transform = `translate(-50%,-50%) translate(${(tmp.x * 0.5 + 0.5) * width}px, ${(-tmp.y * 0.5 + 0.5) * height - 16}px)`;
			el.style.opacity = tmp.z < 1 ? String(emphasis(id) < 1 ? 0.25 : 1) : '0';
		}
	}

	// ------------------------------------------------------------ loop
	const clock = new THREE.Clock();
	let raf = 0;
	let running = false;
	let last = 0;
	const minFrame = opts.mode === 'hero' ? 1000 / 30 : 1000 / 50;
	function frame(dt: number) {
		const autoRotate = !dragging && performance.now() - idleSince > 2500 && !selected;
		if (autoRotate) targetYaw += dt * (opts.mode === 'hero' ? 0.12 : 0.06);
		yaw += (targetYaw - yaw) * Math.min(1, dt * 6);
		pitch += (targetPitch - pitch) * Math.min(1, dt * 6);
		dist += (targetDist - dist) * Math.min(1, dt * 6);
		camera.position.set(Math.sin(yaw) * Math.cos(pitch) * dist, Math.sin(pitch) * dist, Math.cos(yaw) * Math.cos(pitch) * dist);
		camera.lookAt(0, 0, 0);
		renderer.render(scene, camera);
		updateLabels();
	}
	function loop(now: number) {
		if (!running) return;
		raf = requestAnimationFrame(loop);
		if (now - last < minFrame) return;
		last = now;
		frame(Math.min(clock.getDelta(), 0.1));
	}
	function start() {
		if (running || opts.reducedMotion) return;
		running = true;
		clock.getDelta();
		raf = requestAnimationFrame(loop);
	}
	function stop() {
		running = false;
		cancelAnimationFrame(raf);
	}

	function resize() {
		const parent = canvas.parentElement!;
		width = parent.clientWidth;
		height = parent.clientHeight;
		renderer.setSize(width, height, false);
		camera.aspect = width / Math.max(1, height);
		camera.updateProjectionMatrix();
		targetDist = dist = camera.aspect < 1 ? 12 : 9;
		frame(0);
	}
	let visibleOnScreen = true;
	let ready = false;
	const ro = new ResizeObserver(resize);
	ro.observe(canvas.parentElement!);
	const io = new IntersectionObserver(([e]) => {
		visibleOnScreen = e.isIntersecting;
		if (visibleOnScreen && ready) start();
		else stop();
	});
	io.observe(canvas);
	const onVis = () => (document.hidden ? stop() : visibleOnScreen && ready && start());
	document.addEventListener('visibilitychange', onVis);

	resize();
	let disposed = false;
	renderer
		.compileAsync(scene, camera)
		.catch(() => undefined)
		.then(() => {
			if (disposed) return;
			ready = true;
			frame(0);
			if (visibleOnScreen) start();
			opts.onReady?.();
		});

	return {
		setTheme(d) {
			dark = d;
			refresh();
			frame(0);
		},
		setFilter(f) {
			filter = f;
			refresh();
			frame(0);
		},
		select(id) {
			selected = id;
			refresh();
			frame(0);
		},
		dispose() {
			disposed = true;
			stop();
			ro.disconnect();
			io.disconnect();
			document.removeEventListener('visibilitychange', onVis);
			canvas.removeEventListener('pointerdown', onDown);
			canvas.removeEventListener('pointermove', onMove);
			canvas.removeEventListener('pointerup', onUp);
			canvas.removeEventListener('pointerleave', onLeave);
			canvas.removeEventListener('wheel', onWheel);
			scene.traverse((o) => {
				const m = o as THREE.Mesh;
				m.geometry?.dispose?.();
				const mat = m.material as THREE.Material | THREE.Material[] | undefined;
				(Array.isArray(mat) ? mat : mat ? [mat] : []).forEach((x) => x.dispose());
			});
			glowTex.dispose();
			envTex.dispose();
			pmrem.dispose();
			renderer.dispose();
		}
	};
}
