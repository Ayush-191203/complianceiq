<script lang="ts">
	import type { Finding, RegChunk } from '#lib/types.ts';
	import Icon from './Icon.svelte';
	import StatusBadge from './StatusBadge.svelte';

	let { finding, reg, onclose }: { finding: Finding; reg: RegChunk | undefined; onclose: () => void } = $props();

	const norm = (s: string) => s.replace(/\s+/g, ' ').trim();
	/** Split text into [before, match, after] around a (normalised) quote, for <mark> highlighting. */
	function highlight(text: string, quote: string): [string, string, string] | null {
		if (!quote) return null;
		const t = norm(text);
		const q = norm(quote).replace(/^["'“]|["'”.]$/g, '');
		const i = t.toLowerCase().indexOf(q.toLowerCase().slice(0, Math.min(q.length, 160)));
		if (i < 0) return null;
		const end = Math.min(t.length, i + q.length);
		return [t.slice(0, i), t.slice(i, end), t.slice(end)];
	}
	const cited = $derived(finding.retrieved.filter((r) => finding.clause_refs.includes(r.ref)));
	const others = $derived(finding.retrieved.filter((r) => !finding.clause_refs.includes(r.ref)));
	const regHl = $derived(highlight(reg?.text ?? finding.obligation.quote, finding.obligation.quote));
	let panel = $state<HTMLElement>();
	$effect(() => {
		void finding.obligation.id;
		panel?.focus();
	});
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onclose()} />

<div class="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-labelledby="drawer-title">
	<button class="absolute inset-0 bg-black/45" aria-label="Close evidence" onclick={onclose}></button>
	<aside
		bind:this={panel}
		tabindex="-1"
		class="absolute inset-y-0 right-0 flex w-full max-w-4xl animate-rise flex-col border-l border-line bg-bg shadow-lg outline-none"
	>
		<header class="flex items-start gap-3 border-b border-line px-5 py-4 sm:px-7">
			<div class="min-w-0 flex-1">
				<div class="flex flex-wrap items-center gap-2">
					<StatusBadge status={finding.status} />
					<span class="font-mono text-xs text-fg-3">{finding.obligation.regulation.toUpperCase()} {finding.obligation.ref}</span>
					{#if finding.obligation.topic}<span class="chip">{finding.obligation.topic}</span>{/if}
				</div>
				<h2 id="drawer-title" class="mt-2 text-lg leading-snug font-semibold text-balance">{finding.obligation.text}</h2>
			</div>
			<button class="btn-ghost !p-2" onclick={onclose} aria-label="Close"><Icon name="x" /></button>
		</header>

		<div class="flex-1 overflow-y-auto px-5 py-5 sm:px-7">
			{#if finding.status === 'abstain'}
				<div class="mb-5 flex gap-3 rounded-xl border border-abstain/30 bg-abstain/10 p-4 text-sm">
					<Icon name="shield" class="mt-0.5 text-abstain" />
					<div>
						<p class="font-semibold">No finding issued — the claim could not be verified</p>
						<p class="mt-1 text-fg-2">{finding.abstain_reason}</p>
					</div>
				</div>
			{:else}
				<div class="mb-5 grid gap-3 sm:grid-cols-[1fr_auto]">
					<div class="rounded-xl border border-line bg-surface-2 p-4">
						<p class="label mb-1">Why</p>
						<p class="text-sm leading-relaxed">{finding.rationale}</p>
						{#if finding.remediation && finding.status !== 'covered'}
							<p class="label mt-3 mb-1">Remediation</p>
							<p class="text-sm leading-relaxed text-fg-2">{finding.remediation}</p>
						{/if}
					</div>
					<div class="flex min-w-[150px] flex-col justify-center rounded-xl border border-line bg-surface-2 p-4">
						<p class="label mb-1.5">Confidence</p>
						<div class="h-1.5 overflow-hidden rounded-full bg-surface-3"><div class="h-full rounded-full bg-accent-gradient" style="width:{Math.round(finding.confidence * 100)}%"></div></div>
						<p class="mt-1.5 font-mono text-xs text-fg-2">{Math.round(finding.confidence * 100)}% · model-reported</p>
						<p class="mt-2 flex items-center gap-1 text-[11px] text-fg-3">
							<Icon name="check" size={11} class="text-covered" />quotes verified verbatim
						</p>
					</div>
				</div>
			{/if}

			<!-- side-by-side evidence -->
			<div class="grid gap-4 lg:grid-cols-2">
				<section class="rounded-xl border border-line bg-surface-solid" aria-label="Regulation text">
					<header class="flex items-center gap-2 border-b border-line px-4 py-2.5">
						<span class="flex size-6 items-center justify-center rounded-md bg-accent-soft text-accent-text"><Icon name="layers" size={13} /></span>
						<div class="min-w-0">
							<p class="text-xs font-semibold">Regulation</p>
							<p class="truncate text-[11px] text-fg-3">{reg?.section ?? finding.obligation.ref}</p>
						</div>
					</header>
					<p class="px-4 py-3.5 text-[13px] leading-relaxed text-fg-2">
						{#if regHl}{regHl[0]}<mark class="rounded bg-accent/20 px-0.5 text-fg">{regHl[1]}</mark>{regHl[2]}{:else}{reg?.text ?? finding.obligation.quote}{/if}
					</p>
					{#if !finding.obligation.quote_verified}
						<p class="border-t border-line px-4 py-2 text-xs text-conflict">The extracted quote is not present in the regulation text.</p>
					{/if}
				</section>

				<section class="rounded-xl border border-line bg-surface-solid" aria-label="Policy text">
					<header class="flex items-center gap-2 border-b border-line px-4 py-2.5">
						<span class="flex size-6 items-center justify-center rounded-md bg-surface-3 text-fg-2"><Icon name="file" size={13} /></span>
						<div class="min-w-0">
							<p class="text-xs font-semibold">Policy evidence</p>
							<p class="truncate text-[11px] text-fg-3">{cited[0]?.doc_title ?? 'No clause addresses this obligation'}</p>
						</div>
					</header>
					{#if cited.length}
						{#each cited as c (c.ref)}
							{@const hl = highlight(c.text, finding.policy_quote)}
							<div class="border-b border-line px-4 py-3.5 last:border-0">
								<p class="mb-1 font-mono text-[11px] font-semibold text-fg-3">{c.ref}</p>
								<p class="text-[13px] leading-relaxed whitespace-pre-line text-fg-2">
									{#if hl}{hl[0]}<mark class="rounded px-0.5 text-fg {finding.status === 'covered' ? 'bg-covered/25' : finding.status === 'partial' ? 'bg-partial/25' : 'bg-conflict/25'}">{hl[1]}</mark>{hl[2]}{:else}{c.text}{/if}
								</p>
							</div>
						{/each}
					{:else}
						<p class="px-4 py-6 text-center text-sm text-fg-3">
							{finding.status === 'gap' ? 'After searching all policies (and rewriting the search query), no clause addresses this obligation.' : 'No clause cited.'}
						</p>
					{/if}
				</section>
			</div>

			<!-- retrieval trace -->
			<details class="group mt-5 rounded-xl border border-line">
				<summary class="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm font-medium">
					<Icon name="chevronRight" size={14} class="transition-transform group-open:rotate-90" />
					Retrieval trace
					<span class="text-xs font-normal text-fg-3">· {finding.retrieved.length} clauses considered{finding.rewrites.length ? ` · ${finding.rewrites.length} query rewrite(s)` : ''}</span>
				</summary>
				<div class="space-y-3 border-t border-line px-4 py-3">
					{#each finding.rewrites as r, i (i)}
						<p class="text-xs text-fg-2"><span class="font-semibold text-accent">Rewrite {i + 1}:</span> <span class="font-mono">{r}</span></p>
					{/each}
					<ol class="space-y-1.5">
						{#each [...cited, ...others] as c (c.ref)}
							<li class="flex items-baseline gap-2 text-xs">
								<span class="w-14 shrink-0 font-mono font-semibold {finding.clause_refs.includes(c.ref) ? 'text-accent' : 'text-fg-3'}">{c.ref}</span>
								<span class="min-w-0 flex-1 truncate text-fg-2">{c.text}</span>
								<span class="font-mono text-fg-3 tabular-nums">{c.score.toFixed(3)}</span>
							</li>
						{/each}
					</ol>
					<p class="text-[11px] text-fg-3">Hybrid retrieval: dense (Qdrant) + BM25 fused with Reciprocal Rank Fusion; the agent graded these and cited the highlighted ones.</p>
				</div>
			</details>
		</div>
	</aside>
</div>
