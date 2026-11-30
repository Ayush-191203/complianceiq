<script lang="ts">
	import { onMount } from 'svelte';
	import { theme } from '#lib/app.svelte.ts';
	import { onFirstInteraction } from '#lib/interaction.ts';
	import type { ObligationGraph } from '#lib/three/obligationGraph.ts';
	import type { GraphPayload, Status } from '#lib/types.ts';

	let {
		data,
		mode = 'interactive',
		filter = null,
		selected = null,
		onselect,
		class: cls = '',
		showLabels = true
	}: {
		data: GraphPayload;
		mode?: 'hero' | 'interactive';
		filter?: Set<Status> | null;
		selected?: string | null;
		onselect?: (id: string | null) => void;
		class?: string;
		showLabels?: boolean;
	} = $props();

	let canvas = $state<HTMLCanvasElement>();
	let graph: ObligationGraph | null = null;
	let ready = $state(false);
	let tip = $state<{ text: string; x: number; y: number } | null>(null);
	const labelEls = new Map<string, HTMLElement>();
	const sections = $derived(data.nodes.filter((n) => n.kind === 'regulation' || n.kind === 'policy'));
	const byId = $derived(new Map(data.nodes.map((n) => [n.id, n])));

	function register(node: HTMLElement, id: string) {
		labelEls.set(id, node);
		return { destroy: () => labelEls.delete(id) };
	}

	function webglOk(): boolean {
		try {
			if (localStorage.getItem('force3d') === '1') return true;
			const cached = sessionStorage.getItem('webgl-ok');
			if (cached) return cached === '1';
		} catch {
			/* storage blocked */
		}
		let ok = false;
		try {
			const c = document.createElement('canvas');
			const gl = (c.getContext('webgl2') || c.getContext('webgl')) as WebGLRenderingContext | null;
			if (gl) {
				const ext = gl.getExtension('WEBGL_debug_renderer_info');
				const r = ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : '';
				gl.getExtension('WEBGL_lose_context')?.loseContext();
				ok = !/swiftshader|llvmpipe|software|basic render/i.test(r);
			}
		} catch {
			ok = false;
		}
		try {
			sessionStorage.setItem('webgl-ok', ok ? '1' : '0');
		} catch {
			/* storage blocked */
		}
		return ok;
	}

	onMount(() => {
		let disposed = false;
		const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
		const boot = async () => {
			if (disposed || !webglOk()) return;
			const { createObligationGraph } = await import('#lib/three/obligationGraph.ts');
			if (disposed || !canvas) return;
			graph = createObligationGraph(canvas, data, {
				dark: theme.value === 'dark',
				mode,
				reducedMotion,
				labelEls,
				onReady: () => (ready = true),
				onSelect: (id) => onselect?.(id),
				onHover: (id, x, y) => {
					const n = id ? byId.get(id) : null;
					tip = n ? { text: n.kind === 'obligation' ? `${n.label} · ${n.status}` : n.label, x, y } : null;
				}
			});
			graph.setFilter(filter);
			graph.select(selected);
		};
		const ric = (window as any).requestIdleCallback ?? ((f: () => void) => setTimeout(f, 50));
		const cancel = onFirstInteraction(() => ric(boot, { timeout: 1000 }));
		return () => {
			cancel();
			disposed = true;
			graph?.dispose();
			graph = null;
		};
	});

	$effect(() => {
		const d = theme.value === 'dark';
		graph?.setTheme(d);
	});
	$effect(() => {
		const f = filter;
		graph?.setFilter(f);
	});
	$effect(() => {
		const s = selected;
		graph?.select(s);
	});

	// static fallback: orthographic projection of the same layout
	const STATUS_VAR: Record<string, string> = {
		covered: 'var(--st-covered)',
		partial: 'var(--st-partial)',
		gap: 'var(--st-gap)',
		conflict: 'var(--st-conflict)',
		abstain: 'var(--st-abstain)'
	};
	const fill = (n: GraphPayload['nodes'][number]) =>
		n.kind === 'obligation' ? STATUS_VAR[n.status ?? 'abstain'] : n.kind === 'section' || n.kind === 'regulation' ? 'var(--accent)' : 'var(--accent-2)';
	const px = (v: number) => 50 + v * 42;
</script>

<div class="relative h-full w-full {cls}" role="img" aria-label="3D graph of regulation sections, obligations (coloured by status) and the policy clauses that address them. Use the matrix view for a keyboard-accessible version.">
	<svg
		viewBox="0 0 100 100"
		preserveAspectRatio="xMidYMid meet"
		class="pointer-events-none absolute inset-0 h-full w-full transition-opacity duration-700 {ready ? 'opacity-0' : 'opacity-100'}"
		aria-hidden="true"
	>
		<g stroke-width="0.12" opacity="0.45">
			{#each data.links as l, i (i)}
				{@const a = byId.get(l.source)}
				{@const b = byId.get(l.target)}
				{#if a && b}
					<line x1={px(a.x)} y1={px(-a.y)} x2={px(b.x)} y2={px(-b.y)} stroke={fill(a.kind === 'obligation' ? a : b)} />
				{/if}
			{/each}
		</g>
		{#each data.nodes as n (n.id)}
			{#if !filter || n.kind !== 'obligation' || filter.has((n.status ?? 'abstain') as Status)}
				<circle cx={px(n.x)} cy={px(-n.y)} r={n.kind === 'regulation' || n.kind === 'policy' ? 2.2 : n.kind === 'section' ? 1.2 : n.kind === 'clause' ? 0.9 : 0.8} fill={fill(n)} opacity={0.9} />
			{/if}
		{/each}
	</svg>
	<canvas
		bind:this={canvas}
		class="absolute inset-0 h-full w-full transition-opacity duration-700 {ready ? 'opacity-100' : 'opacity-0'}"
		aria-hidden="true"
	></canvas>
	{#if showLabels}
		{#each sections as s (s.id)}
			<span
				use:register={s.id}
				class="pointer-events-none absolute top-0 left-0 rounded-md border border-line bg-surface-solid/85 px-2 py-0.5 text-[11px] font-semibold whitespace-nowrap text-fg opacity-0 shadow-sm transition-opacity"
				aria-hidden="true">{s.label}</span
			>
		{/each}
	{/if}
	{#if tip}
		<div
			class="pointer-events-none absolute z-10 rounded-lg border border-line bg-surface-solid px-2.5 py-1.5 text-xs font-medium shadow-lg"
			style="left:{tip.x + 14}px;top:{tip.y + 14}px"
		>
			{tip.text}
		</div>
	{/if}
</div>
