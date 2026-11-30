<script lang="ts">
	import { STATUS_META, STATUSES, type Status, type Summary } from '#lib/types.ts';

	let {
		summary,
		filter,
		ontoggle
	}: { summary: Summary; filter: Set<Status>; ontoggle: (s: Status) => void } = $props();

	const total = $derived(summary.obligations || 1);
	const pct = $derived(Math.round(summary.coverage_score * 100));
	const R = 26;
	const C = 2 * Math.PI * R;
	const bg: Record<Status, string> = {
		covered: 'bg-covered',
		partial: 'bg-partial',
		gap: 'bg-gap',
		conflict: 'bg-conflict',
		abstain: 'bg-abstain'
	};
</script>

<div class="flex flex-wrap items-center gap-x-6 gap-y-4">
	<div class="flex items-center gap-3" title="Covered + ½ partial, over judged obligations">
		<svg width="64" height="64" viewBox="0 0 64 64" class="-rotate-90" aria-hidden="true">
			<circle cx="32" cy="32" r={R} fill="none" stroke="var(--surface-3)" stroke-width="7" />
			<circle
				cx="32"
				cy="32"
				r={R}
				fill="none"
				stroke="url(#cov)"
				stroke-width="7"
				stroke-linecap="round"
				stroke-dasharray="{(C * pct) / 100} {C}"
			/>
			<defs>
				<linearGradient id="cov" x1="0" x2="1"><stop offset="0" stop-color="var(--accent)" /><stop offset="1" stop-color="var(--st-covered)" /></linearGradient>
			</defs>
		</svg>
		<div>
			<p class="text-2xl font-semibold tracking-tight tabular-nums">{pct}%</p>
			<p class="text-xs text-fg-3">coverage score</p>
		</div>
	</div>

	<div class="min-w-[260px] flex-1">
		<div class="flex h-2.5 overflow-hidden rounded-full bg-surface-3" role="img" aria-label="Distribution of finding statuses">
			{#each STATUSES as s (s)}
				{#if summary.counts[s]}
					<div class="{bg[s]} transition-opacity {filter.has(s) ? '' : 'opacity-20'}" style="width:{(100 * summary.counts[s]) / total}%"></div>
				{/if}
			{/each}
		</div>
		<div class="mt-2.5 flex flex-wrap gap-1.5" role="group" aria-label="Filter by status">
			{#each STATUSES as s (s)}
				<button
					class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition-all {filter.has(s)
						? 'border-line-strong bg-surface-solid text-fg shadow-sm'
						: 'border-line text-fg-3 line-through decoration-fg-3/40'}"
					aria-pressed={filter.has(s)}
					onclick={() => ontoggle(s)}
					title={STATUS_META[s].hint}
				>
					<span class="size-2 rounded-full {bg[s]}"></span>
					{STATUS_META[s].label}
					<span class="font-mono tabular-nums text-fg-3">{summary.counts[s]}</span>
				</button>
			{/each}
		</div>
	</div>
</div>
