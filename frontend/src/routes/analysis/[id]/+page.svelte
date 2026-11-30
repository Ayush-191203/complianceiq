<script lang="ts">
	import { page } from '$app/state';
	import { api, ApiError } from '#lib/api.ts';
	import { server } from '#lib/app.svelte.ts';
	import Checklist from '#lib/components/Checklist.svelte';
	import FindingDrawer from '#lib/components/FindingDrawer.svelte';
	import GraphScene from '#lib/components/GraphScene.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import Matrix from '#lib/components/Matrix.svelte';
	import SummaryBar from '#lib/components/SummaryBar.svelte';
	import { STATUSES, type Bundle, type Status } from '#lib/types.ts';

	const id = $derived(page.params.id ?? 'demo');
	let bundle = $state<Bundle | null>(null);
	let error = $state<string | null>(null);
	let tab = $state<'matrix' | 'graph' | 'checklist'>('matrix');
	let filter = $state<Set<Status>>(new Set(STATUSES));
	let query = $state('');
	let selected = $state<string | null>(null);

	$effect(() => {
		const rid = id;
		bundle = null;
		error = null;
		(async () => {
			try {
				if (rid === 'demo') bundle = await api.demo();
				else {
					await server.ensure();
					const b = await api.analysis(rid);
					if (!b.summary) {
						location.replace(`/analyze?watch=${rid}`);
						return;
					}
					bundle = b as Bundle;
				}
			} catch (e) {
				error = e instanceof ApiError && e.status === 404 ? 'This analysis has expired (live analyses are kept for an hour).' : 'Could not load the analysis.';
			}
		})();
	});

	const findings = $derived(bundle?.analysis.findings ?? []);
	const policies = $derived.by(() => {
		const docs = new Set<string>();
		for (const f of findings) for (const r of f.retrieved) docs.add(r.doc_title);
		return [...docs].sort();
	});
	const current = $derived(findings.find((f) => f.obligation.id === selected) ?? null);
	const graphSel = $derived(selected ? `ob:${selected}` : null);
	function toggle(s: Status) {
		const n = new Set(filter);
		if (n.has(s) && n.size > 1) n.delete(s);
		else n.add(s);
		filter = n;
	}
	function fromGraph(nodeId: string | null) {
		if (nodeId?.startsWith('ob:')) selected = nodeId.slice(3);
	}
	const regs = $derived((bundle?.analysis.regulation_ids ?? []).map((r) => (r === 'gdpr' ? 'GDPR' : r === 'rbi' ? 'RBI IT Governance 2023' : r)));
</script>

<svelte:head>
	<title>{id === 'demo' ? 'Demo analysis' : 'Analysis'} — ComplianceIQ</title>
</svelte:head>

<div class="mx-auto max-w-7xl px-4 py-6 sm:px-8">
	{#if error}
		<div class="mx-auto mt-16 max-w-md text-center" role="alert">
			<p class="text-lg font-semibold">{error}</p>
			<div class="mt-6 flex justify-center gap-2">
				<a href="/analysis/demo" class="btn-secondary">Open the demo</a>
				<a href="/analyze" class="btn-primary">New analysis</a>
			</div>
		</div>
	{:else if !bundle}
		<div aria-busy="true" aria-label="Loading analysis">
			<div class="skeleton mb-3 h-8 w-2/3"></div>
			<div class="skeleton mb-8 h-4 w-1/3"></div>
			<div class="skeleton mb-4 h-16 w-full"></div>
			<div class="skeleton h-[60vh] w-full"></div>
		</div>
	{:else}
		{@const a = bundle.analysis}
		<header class="mb-6">
			<div class="mb-2 flex flex-wrap items-center gap-2">
				{#if a.is_demo}<span class="chip !border-accent/25 !bg-accent-soft !text-accent-text"><Icon name="play" size={11} /> Recorded real run</span>{/if}
				<span class="chip">Policies: synthetic “Acme Pay”</span>
				<span class="chip font-mono">{a.findings.length} obligations · {a.usage.llm_calls} LLM calls · ${a.usage.cost_usd.toFixed(3)}{a.latency_s ? ` · ${Math.round(a.latency_s)}s` : ''}</span>
			</div>
			<h1 class="text-2xl font-semibold tracking-tight text-balance sm:text-3xl">{regs.join(' + ')} <span class="text-fg-3">vs internal policies</span></h1>
			<p class="mt-1 text-sm text-fg-3">{policies.length} policy documents cited across {a.findings.length} obligations</p>
		</header>

		<div class="card mb-5 rounded-2xl p-5"><SummaryBar summary={bundle.summary} {filter} ontoggle={toggle} /></div>

		<div class="no-print mb-4 flex flex-wrap items-center gap-3">
			<div class="inline-flex rounded-xl border border-line bg-surface-2 p-1" role="tablist" aria-label="Views">
				{#each [['matrix', 'Gap matrix'], ['graph', 'Obligation graph'], ['checklist', 'Remediation']] as [k, label] (k)}
					<button
						role="tab"
						aria-selected={tab === k}
						class="rounded-lg px-3 py-1.5 text-sm font-medium whitespace-nowrap transition-all sm:px-4 {tab === k ? 'bg-surface-solid text-fg shadow-md' : 'text-fg-3 hover:text-fg'}"
						onclick={() => (tab = k as typeof tab)}>{label}</button
					>
				{/each}
			</div>
			{#if tab === 'matrix'}
				<label class="relative ml-auto w-full sm:w-72">
					<span class="sr-only">Search obligations</span>
					<Icon name="search" size={14} class="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-fg-3" />
					<input bind:value={query} placeholder="Search obligations, clauses…" class="w-full rounded-xl border border-line bg-surface-solid py-2 pr-3 pl-9 text-sm placeholder:text-fg-3 focus:border-accent/60 focus:outline-none" />
				</label>
			{/if}
		</div>

		{#if tab === 'matrix'}
			<Matrix {findings} {policies} {filter} {query} {selected} onselect={(i) => (selected = i)} />
			<p class="mt-2 text-xs text-fg-3">Rows: obligations extracted from the regulation · columns: policy documents · a cell shows the clause cited for that obligation, coloured by status.</p>
		{:else if tab === 'graph'}
			<div class="grid gap-4 lg:grid-cols-[1fr_280px]">
				<div class="edge glass relative h-[62vh] min-h-[420px] overflow-hidden rounded-2xl">
					<div class="dot-grid absolute inset-0 opacity-60"></div>
					<GraphScene data={bundle.graph} mode="interactive" filter={filter} selected={graphSel} onselect={fromGraph} />
					<p class="pointer-events-none absolute bottom-3 left-4 text-[11px] text-fg-3">Drag to rotate · click an obligation for evidence · Ctrl + scroll to zoom</p>
				</div>
				<aside class="space-y-4">
					<div class="card rounded-xl p-4">
						<p class="label mb-2">Legend</p>
						<ul class="space-y-1.5 text-xs text-fg-2">
							<li class="flex items-center gap-2"><span class="size-3.5 rounded-full bg-accent"></span>Regulation (hub) and its articles</li>
							<li class="flex items-center gap-2"><span class="size-3.5 rounded-full bg-accent-2"></span>Policy document (hub) and its clauses</li>
							<li class="flex items-center gap-2"><span class="size-2.5 rounded-full bg-fg-3"></span>Obligation (coloured by status)</li>
						</ul>
					</div>
					{#if bundle.graph.stats.most_loaded_clauses?.length}
						<div class="card rounded-xl p-4">
							<p class="label mb-2">Most relied-on clauses</p>
							<ul class="space-y-1.5">
								{#each bundle.graph.stats.most_loaded_clauses as c (c.clause)}
									<li class="flex items-center justify-between text-xs"><span class="font-mono">{c.clause}</span><span class="text-fg-3">{c.obligations} obligations</span></li>
								{/each}
							</ul>
							<p class="mt-2 text-[11px] text-fg-3">Single points of failure: weakening one of these clauses affects several obligations.</p>
						</div>
					{/if}
					{#if bundle.graph.stats.sections_without_support?.length}
						<div class="card rounded-xl p-4">
							<p class="label mb-2">Sections with no supporting control</p>
							<div class="flex flex-wrap gap-1.5">
								{#each bundle.graph.stats.sections_without_support as s (s)}<span class="chip !text-gap">{s}</span>{/each}
							</div>
						</div>
					{/if}
				</aside>
			</div>
		{:else}
			<Checklist rows={bundle.checklist} name="complianceiq-remediation-{id}" />
		{/if}
	{/if}
</div>

{#if current && bundle}
	<FindingDrawer finding={current} reg={bundle.reg_chunks[current.obligation.chunk_id]} onclose={() => (selected = null)} />
{/if}
