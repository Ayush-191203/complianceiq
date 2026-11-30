<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api, ApiError, type UploadInfo } from '#lib/api.ts';
	import { server } from '#lib/app.svelte.ts';
	import Icon from '#lib/components/Icon.svelte';
	import StatusBadge from '#lib/components/StatusBadge.svelte';
	import type { CorpusInfo, Finding } from '#lib/types.ts';

	const MAX_SECTIONS = 8;
	let corpus = $state<CorpusInfo | null>(null);
	let loadError = $state<string | null>(null);
	let chosen = $state<Record<string, Set<string>>>({});
	let policyOn = $state<Set<string>>(new Set());
	let uploads = $state<UploadInfo[]>([]);
	let uploading = $state(false);
	let uploadError = $state<string | null>(null);
	let dragging = $state(false);
	let running = $state<{ id: string; status: string; total: number; findings: Finding[]; error: string | null } | null>(null);
	let starting = $state(false);
	let startError = $state<string | null>(null);

	const presets: { name: string; pick: Record<string, number[]> }[] = [
		{ name: 'Breach & incident response', pick: { gdpr: [33, 34], rbi: [27] } },
		{ name: 'Security controls', pick: { gdpr: [32], rbi: [16, 19, 26] } },
		{ name: 'Data-subject rights', pick: { gdpr: [12, 15, 17] } },
		{ name: 'Resilience & DR', pick: { rbi: [28, 29] } }
	];

	onMount(async () => {
		const watch = page.url.searchParams.get('watch');
		await server.ensure();
		try {
			corpus = await api.corpus();
			policyOn = new Set(corpus.policies.map((p) => p.id));
			applyPreset(presets[0]);
			if (watch) follow(watch);
		} catch (e) {
			loadError = e instanceof Error ? e.message : 'Could not reach the server.';
		}
	});

	const total = $derived(Object.values(chosen).reduce((n, s) => n + s.size, 0));
	const secNum = (s: string) => Number(/^(?:Article|Section) (\d+)/.exec(s)?.[1]);

	function applyPreset(p: (typeof presets)[number]) {
		if (!corpus) return;
		const next: Record<string, Set<string>> = {};
		for (const r of corpus.regulations) {
			const want = p.pick[r.id] ?? [];
			next[r.id] = new Set(r.sections.filter((s) => want.includes(secNum(s))));
		}
		chosen = next;
	}
	function toggleSection(rid: string, s: string) {
		const cur = new Set(chosen[rid] ?? []);
		if (cur.has(s)) cur.delete(s);
		else if (total < MAX_SECTIONS) cur.add(s);
		chosen = { ...chosen, [rid]: cur };
	}
	function togglePolicy(id: string) {
		const n = new Set(policyOn);
		if (n.has(id)) n.delete(id);
		else n.add(id);
		policyOn = n;
	}

	async function onFiles(files: FileList | null, kind: 'policy' | 'regulation') {
		if (!files?.length) return;
		uploading = true;
		uploadError = null;
		try {
			for (const f of Array.from(files).slice(0, 4)) {
				const u = await api.upload(f, kind);
				uploads = [...uploads, u];
				if (kind === 'policy') policyOn = new Set([...policyOn, u.id]);
				else chosen = { ...chosen, [u.id]: new Set(u.sections.slice(0, Math.max(0, MAX_SECTIONS - total))) };
			}
		} catch (e) {
			uploadError = e instanceof ApiError ? e.message : 'Upload failed.';
		} finally {
			uploading = false;
			dragging = false;
		}
	}

	async function start() {
		startError = null;
		starting = true;
		try {
			const regulation_ids = Object.entries(chosen).filter(([, s]) => s.size).map(([r]) => r);
			const sections = Object.fromEntries(Object.entries(chosen).filter(([, s]) => s.size).map(([r, s]) => [r, [...s]]));
			const r = await api.start({ regulation_ids, sections, policy_ids: [...policyOn] });
			follow(r.id);
		} catch (e) {
			startError = e instanceof ApiError ? e.message : 'Could not start the analysis.';
		} finally {
			starting = false;
		}
	}

	function follow(id: string) {
		running = { id, status: 'queued', total: 0, findings: [], error: null };
		history.replaceState(history.state, '', `/analyze?watch=${id}`);
		const es = new EventSource(api.eventsUrl(id));
		es.onmessage = (m) => {
			const e = JSON.parse(m.data);
			if (!running) return;
			if (e.type === 'status') {
				running.status = e.data.status;
				if (e.data.obligations) running.total = e.data.obligations;
				if (e.data.error) running.error = e.data.error;
			} else if (e.type === 'finding') {
				running.findings = [e.data.finding, ...running.findings];
				running.total = e.data.total;
			} else if (e.type === 'result') {
				es.close();
				goto(`/analysis/${id}`);
			}
		};
		es.addEventListener('end', () => es.close());
		es.onerror = () => {
			es.close();
			if (running && running.status !== 'done') running.error = 'Lost connection to the analysis. It may have expired.';
		};
	}
	const pct = $derived(running && running.total ? Math.round((100 * running.findings.length) / running.total) : 0);
	const short = (t: string) => t.replace(/^Acme Pay — /, '');
</script>

<svelte:head>
	<title>Analyze your policies — ComplianceIQ</title>
</svelte:head>

<div class="mx-auto max-w-5xl px-4 py-8 sm:px-8">
	<h1 class="text-3xl font-semibold tracking-tight">Run a live analysis</h1>
	<p class="mt-2 text-fg-2">
		Pick regulation sections and the policies to test against, or upload your own (PDF, Markdown, text). Live runs are capped at {MAX_SECTIONS}
		sections to keep this public demo free; the <a href="/analysis/demo" class="text-accent underline">demo analysis</a> covers the full corpus.
	</p>

	{#if running}
		<section class="edge glass mt-8 rounded-2xl p-6" aria-live="polite">
			<div class="flex flex-wrap items-center gap-3">
				{#if running.error}
					<Icon name="alert" class="text-conflict" />
					<p class="font-medium text-conflict">{running.error}</p>
				{:else}
					<span class="size-4 animate-spin rounded-full border-2 border-accent/30 border-t-accent"></span>
					<p class="font-medium">
						{running.status === 'extracting' ? 'Extracting obligations from the regulation…' : running.status === 'analyzing' ? `Checking obligations against policies · ${running.findings.length}/${running.total}` : 'Starting…'}
					</p>
				{/if}
			</div>
			<div class="mt-4 h-1.5 overflow-hidden rounded-full bg-surface-3"><div class="h-full rounded-full bg-accent-gradient transition-[width] duration-500" style="width:{running.status === 'extracting' ? 8 : pct}%"></div></div>
			<ul class="mt-5 max-h-[50vh] space-y-2 overflow-y-auto">
				{#each running.findings as f (f.obligation.id)}
					<li class="flex animate-rise items-start gap-3 rounded-lg border border-line bg-surface-solid px-3 py-2">
						<StatusBadge status={f.status} size="xs" />
						<div class="min-w-0">
							<p class="font-mono text-[11px] text-fg-3">{f.obligation.regulation.toUpperCase()} {f.obligation.ref} {f.clause_refs.length ? `→ ${f.clause_refs.join(', ')}` : ''}</p>
							<p class="text-sm">{f.obligation.text}</p>
						</div>
					</li>
				{/each}
			</ul>
		</section>
	{:else if loadError}
		<p class="mt-8 rounded-xl border border-conflict/30 bg-conflict/10 p-4 text-sm text-conflict" role="alert">{loadError}</p>
	{:else if !corpus}
		<div class="mt-8 space-y-3" aria-busy="true">
			<div class="skeleton h-40"></div>
			<div class="skeleton h-40"></div>
			{#if server.state === 'waking'}<p class="text-center text-sm text-fg-3">Waking up the analysis server (free tier) — about a minute…</p>{/if}
		</div>
	{:else}
		<section class="mt-8" aria-labelledby="s1">
			<div class="mb-3 flex flex-wrap items-baseline justify-between gap-2">
				<h2 id="s1" class="text-lg font-semibold">1 · Regulation sections <span class="font-mono text-sm text-fg-3">{total}/{MAX_SECTIONS}</span></h2>
				<div class="flex flex-wrap gap-1.5">
					{#each presets as p (p.name)}<button class="chip hover:border-line-strong hover:text-fg" onclick={() => applyPreset(p)}>{p.name}</button>{/each}
				</div>
			</div>
			<div class="grid gap-3 md:grid-cols-2">
				{#each [...corpus.regulations, ...uploads.filter((u) => u.kind === 'regulation').map((u) => ({ id: u.id, title: u.title, source: 'uploaded', paragraphs: u.chunks, sections: u.sections }))] as r (r.id)}
					<div class="card rounded-xl p-4">
						<p class="text-sm font-semibold">{r.id === 'gdpr' ? 'GDPR (EU) 2016/679' : r.id === 'rbi' ? 'RBI IT Governance Directions 2023' : r.title}</p>
						<p class="mb-3 text-xs text-fg-3">{r.source === 'uploaded' ? 'Uploaded' : 'Official text'} · {r.paragraphs} paragraphs</p>
						<ul class="max-h-56 space-y-1 overflow-y-auto pr-1">
							{#each r.sections as s (s)}
								{@const on = chosen[r.id]?.has(s) ?? false}
								<li>
									<label class="flex cursor-pointer items-start gap-2 rounded-md px-1.5 py-1 text-[13px] hover:bg-surface-2 {!on && total >= MAX_SECTIONS ? 'opacity-50' : ''}">
										<input type="checkbox" class="mt-0.5 accent-[var(--accent)]" checked={on} disabled={!on && total >= MAX_SECTIONS} onchange={() => toggleSection(r.id, s)} />
										<span class="leading-snug">{s}</span>
									</label>
								</li>
							{/each}
						</ul>
					</div>
				{/each}
			</div>
		</section>

		<section class="mt-8" aria-labelledby="s2">
			<h2 id="s2" class="mb-3 text-lg font-semibold">2 · Policies to test</h2>
			<div class="grid gap-2 sm:grid-cols-2">
				{#each [...corpus.policies.map((p) => ({ id: p.id, title: short(p.title), meta: `${p.clauses} clauses · synthetic` })), ...uploads.filter((u) => u.kind === 'policy').map((u) => ({ id: u.id, title: u.title, meta: `${u.chunks} chunks${u.tables ? ` · ${u.tables} tables` : ''} · uploaded` }))] as p (p.id)}
					<label class="card flex cursor-pointer items-center gap-3 rounded-xl px-3.5 py-2.5 {policyOn.has(p.id) ? '' : 'opacity-60'}">
						<input type="checkbox" class="accent-[var(--accent)]" checked={policyOn.has(p.id)} onchange={() => togglePolicy(p.id)} />
						<span class="min-w-0 flex-1"><span class="block truncate text-sm font-medium">{p.title}</span><span class="text-xs text-fg-3">{p.meta}</span></span>
					</label>
				{/each}
			</div>

			<div
				class="mt-3 rounded-2xl border-2 border-dashed p-6 text-center transition-colors {dragging ? 'border-accent bg-accent-soft' : 'border-line'}"
				role="region"
				aria-label="Upload documents"
				ondragover={(e) => {
					e.preventDefault();
					dragging = true;
				}}
				ondragleave={() => (dragging = false)}
				ondrop={(e) => {
					e.preventDefault();
					onFiles(e.dataTransfer?.files ?? null, 'policy');
				}}
			>
				<Icon name="download" size={20} class="mx-auto mb-2 rotate-180 text-fg-3" />
				<p class="text-sm font-medium">Drop your own policy documents here</p>
				<p class="mt-1 text-xs text-fg-3">PDF, Markdown or text · up to 3 MB · kept in memory for an hour, never stored</p>
				<div class="mt-3 flex flex-wrap justify-center gap-2">
					<label class="btn-secondary cursor-pointer !py-1.5">
						<input type="file" class="sr-only" accept=".pdf,.md,.txt" multiple onchange={(e) => onFiles(e.currentTarget.files, 'policy')} />Upload policy
					</label>
					<label class="btn-ghost cursor-pointer !py-1.5">
						<input type="file" class="sr-only" accept=".pdf,.md,.txt" onchange={(e) => onFiles(e.currentTarget.files, 'regulation')} />Upload a regulation instead
					</label>
				</div>
				{#if uploading}<p class="mt-3 text-xs text-fg-2">Parsing and indexing (table-aware chunking, embeddings)…</p>{/if}
				{#if uploadError}<p class="mt-3 text-xs text-conflict" role="alert">{uploadError}</p>{/if}
			</div>
		</section>

		<div class="mt-8 flex flex-wrap items-center gap-3">
			<button class="btn-primary !px-6 !py-3" disabled={!total || !policyOn.size || starting || server.state !== 'ready'} onclick={start}>
				{#if starting}<span class="size-4 animate-spin rounded-full border-2 border-white/40 border-t-white"></span>{:else}<Icon name="play" size={14} />{/if}
				Analyze {total} section{total === 1 ? '' : 's'}
			</button>
			<p class="text-xs text-fg-3">≈ {Math.max(1, Math.round(total * 0.6))}–{total * 2} min · rate-limited public demo</p>
			{#if startError}<p class="w-full text-sm text-conflict" role="alert">{startError}</p>{/if}
		</div>
	{/if}
</div>
