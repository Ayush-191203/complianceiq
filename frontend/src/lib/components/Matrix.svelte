<script lang="ts">
	import type { Finding, Status } from '#lib/types.ts';
	import StatusBadge from './StatusBadge.svelte';

	let {
		findings,
		policies,
		filter,
		query,
		selected,
		onselect
	}: {
		findings: Finding[];
		policies: string[];
		filter: Set<Status>;
		query: string;
		selected: string | null;
		onselect: (id: string) => void;
	} = $props();

	const bg: Record<Status, string> = {
		covered: 'bg-covered',
		partial: 'bg-partial',
		gap: 'bg-gap',
		conflict: 'bg-conflict',
		abstain: 'bg-abstain'
	};
	const short = (t: string) =>
		t
			.replace(/^Acme Pay — /, '')
			.replace(/\s*\(.*\)\s*$/, '')
			.replace(/ Policy| Standard/, '');

	const rows = $derived.by(() => {
		const q = query.trim().toLowerCase();
		return findings.filter(
			(f) =>
				filter.has(f.status) &&
				(!q ||
					`${f.obligation.ref} ${f.obligation.text} ${f.obligation.topic} ${f.clause_refs.join(' ')}`
						.toLowerCase()
						.includes(q))
		);
	});
	const groups = $derived.by(() => {
		const m = new Map<string, Finding[]>();
		for (const f of rows) {
			const k = `${f.obligation.regulation.toUpperCase()} ${f.obligation.ref.split('(')[0]}`;
			m.set(k, [...(m.get(k) ?? []), f]);
		}
		return [...m.entries()];
	});
	function docOf(f: Finding, ref: string) {
		return f.retrieved.find((r) => r.ref === ref)?.doc_title ?? '';
	}
	function cell(f: Finding, doc: string): string[] {
		return f.clause_refs.filter((r) => docOf(f, r) === doc);
	}
</script>

<div class="card overflow-hidden rounded-2xl">
	<div class="max-h-[70dvh] overflow-auto">
		<table class="w-full min-w-[880px] border-separate border-spacing-0 text-sm">
			<thead class="sticky top-0 z-10">
				<tr class="bg-surface-solid/95 backdrop-blur">
					<th scope="col" class="sticky left-0 z-20 w-[34%] border-b border-line bg-surface-solid px-4 py-3 text-left text-xs font-semibold text-fg-3">
						Obligation
					</th>
					<th scope="col" class="border-b border-line px-2 py-3 text-left text-xs font-semibold text-fg-3">Status</th>
					{#each policies as p (p)}
						<th scope="col" class="border-b border-line px-1.5 py-3 text-center text-[11px] leading-tight font-semibold text-fg-3" title={p}>
							{short(p)}
						</th>
					{/each}
				</tr>
			</thead>
			<tbody>
				{#each groups as [section, fs] (section)}
					<tr>
						<th colspan={policies.length + 2} scope="rowgroup" class="sticky left-0 bg-surface-2 px-4 py-1.5 text-left text-[11px] font-semibold tracking-wide text-fg-3 uppercase">
							{section}
						</th>
					</tr>
					{#each fs as f (f.obligation.id)}
						{@const active = selected === f.obligation.id}
						<tr
							class="group cursor-pointer transition-colors {active ? 'bg-accent-soft/60' : 'hover:bg-surface-2'}"
							onclick={() => onselect(f.obligation.id)}
						>
							<td class="sticky left-0 border-b border-line px-4 py-2.5 {active ? 'bg-accent-soft' : 'bg-surface-solid group-hover:bg-surface-2'}">
								<button class="block w-full text-left focus-visible:outline-none" aria-label="Open evidence for {f.obligation.ref}" onclick={(e) => { e.stopPropagation(); onselect(f.obligation.id); }}>
									<span class="font-mono text-[11px] text-fg-3">{f.obligation.ref}</span>
									<span class="line-clamp-2 text-[13px] leading-snug text-fg">{f.obligation.text}</span>
								</button>
							</td>
							<td class="border-b border-line px-2 py-2.5"><StatusBadge status={f.status} size="xs" /></td>
							{#each policies as p (p)}
								{@const refs = cell(f, p)}
								<td class="border-b border-line px-1.5 py-2.5 text-center">
									{#if refs.length}
										<span class="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white {bg[f.status]}" title="{refs.join(', ')} · {f.status}">
											{refs[0]}{refs.length > 1 ? ` +${refs.length - 1}` : ''}
										</span>
									{:else if f.status === 'gap' && p === policies[0]}
										<span class="sr-only">no clause</span>
									{:else}
										<span class="mx-auto block size-1.5 rounded-full bg-line" aria-hidden="true"></span>
									{/if}
								</td>
							{/each}
						</tr>
					{/each}
				{:else}
					<tr><td colspan={policies.length + 2} class="px-4 py-12 text-center text-sm text-fg-3">No obligations match these filters.</td></tr>
				{/each}
			</tbody>
		</table>
	</div>
</div>
