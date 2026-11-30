<script lang="ts">
	import type { ChecklistRow } from '#lib/types.ts';
	import Icon from './Icon.svelte';
	import StatusBadge from './StatusBadge.svelte';

	let { rows, name = 'remediation' }: { rows: ChecklistRow[]; name?: string } = $props();
	let done = $state<Set<number>>(new Set());

	function csv() {
		const cols = Object.keys(rows[0] ?? { priority: '' }) as (keyof ChecklistRow)[];
		const esc = (v: string) => `"${String(v ?? '').replace(/"/g, '""')}"`;
		const body = [cols.join(','), ...rows.map((r) => cols.map((c) => esc(r[c])).join(','))].join('\n');
		const url = URL.createObjectURL(new Blob([body], { type: 'text/csv' }));
		Object.assign(document.createElement('a'), { href: url, download: `${name}.csv` }).click();
		setTimeout(() => URL.revokeObjectURL(url), 1000);
	}
	function toggle(i: number) {
		const n = new Set(done);
		if (n.has(i)) n.delete(i);
		else n.add(i);
		done = n;
	}
</script>

<div class="no-print mb-4 flex flex-wrap items-center gap-2">
	<p class="text-sm text-fg-2">
		<span class="font-semibold text-fg">{rows.length}</span> actions ·
		<span class="text-conflict">{rows.filter((r) => r.priority === 'P1').length} P1</span> ·
		<span class="text-partial">{rows.filter((r) => r.priority === 'P2').length} P2</span>
	</p>
	<div class="ml-auto flex gap-2">
		<button class="btn-secondary !py-1.5" onclick={csv}><Icon name="download" size={14} /> CSV</button>
		<button class="btn-secondary !py-1.5" onclick={() => print()}><Icon name="printer" size={14} /> PDF</button>
	</div>
</div>

<ol class="space-y-3">
	{#each rows as r, i (i)}
		<li class="card rounded-xl p-4 transition-opacity {done.has(i) ? 'opacity-50' : ''}">
			<div class="flex items-start gap-3">
				<input
					type="checkbox"
					class="no-print mt-1 size-4 accent-[var(--accent)]"
					checked={done.has(i)}
					onchange={() => toggle(i)}
					aria-label="Mark {r.reference} as done"
				/>
				<div class="min-w-0 flex-1">
					<div class="flex flex-wrap items-center gap-2">
						<span class="rounded-md px-1.5 py-0.5 font-mono text-[11px] font-bold {r.priority === 'P1' ? 'bg-conflict/15 text-conflict' : 'bg-partial/15 text-partial'}">{r.priority}</span>
						<StatusBadge status={r.status} size="xs" />
						<span class="font-mono text-xs text-fg-3">{r.regulation} {r.reference}</span>
						{#if r.owner_document}<span class="text-xs text-fg-3">→ {r.owner_document.replace('Acme Pay — ', '')}</span>{/if}
					</div>
					<p class="mt-1.5 text-sm font-medium {done.has(i) ? 'line-through' : ''}">{r.action}</p>
					<p class="mt-1 text-xs leading-relaxed text-fg-3">{r.rationale}</p>
					<div class="mt-2.5 grid gap-2 text-xs sm:grid-cols-2">
						<blockquote class="border-l-2 border-accent/60 pl-2.5 text-fg-2"><span class="font-semibold text-fg-3">Regulation:</span> {r.regulation_quote}</blockquote>
						{#if r.policy_quote}
							<blockquote class="border-l-2 border-line-strong pl-2.5 text-fg-2"><span class="font-semibold text-fg-3">{r.policy_clauses}:</span> {r.policy_quote}</blockquote>
						{:else}
							<p class="border-l-2 border-gap/60 pl-2.5 text-fg-3">No existing clause — new policy text needed.</p>
						{/if}
					</div>
				</div>
			</div>
		</li>
	{:else}
		<li class="card rounded-xl p-10 text-center text-sm text-fg-3">Nothing to remediate. Every analysed obligation is covered.</li>
	{/each}
</ol>
