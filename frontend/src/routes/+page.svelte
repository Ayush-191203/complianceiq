<script lang="ts">
	import { onMount } from 'svelte';
	import GraphScene from '#lib/components/GraphScene.svelte';
	import Icon, { type IconName } from '#lib/components/Icon.svelte';
	import StatusBadge from '#lib/components/StatusBadge.svelte';
	import { tilt } from '#lib/tilt.ts';
	import type { Finding, GraphPayload } from '#lib/types.ts';

	interface Metrics {
		obligations: number;
		policies_clauses: number;
		status_accuracy: number;
		abstention_accuracy: number;
		recall_at_5: number;
		issue_recall: number;
		cost_per_obligation: number;
	}
	let graph = $state<GraphPayload | null>(null);
	let featured = $state<{ finding: Finding; reg_text: string } | null>(null);
	let metrics = $state<Metrics | null>(null);

	onMount(async () => {
		const [g, f, m] = await Promise.all(
			['/demo/graph.json', '/demo/featured.json', '/demo/metrics.json'].map((u) =>
				fetch(u)
					.then((r) => (r.ok ? r.json() : null))
					.catch(() => null)
			)
		);
		graph = g;
		featured = f;
		metrics = m;
	});

	const steps: { icon: IconName; title: string; body: string }[] = [
		{ icon: 'file', title: 'Extract', body: 'Every obligation is pulled from the regulation with a verbatim quote, checked against the source.' },
		{ icon: 'search', title: 'Retrieve', body: 'Hybrid search (Qdrant dense + BM25, fused with RRF) finds candidate policy clauses.' },
		{ icon: 'refresh', title: 'Assess & correct', body: 'An agent grades the clauses; if they are not enough it rewrites the query and searches again.' },
		{ icon: 'shield', title: 'Verify or abstain', body: 'A finding ships only if both quotes exist verbatim. Otherwise the system abstains and says why.' },
		{ icon: 'layers', title: 'Act', body: 'Gap matrix, 3D obligation graph and a prioritised remediation checklist with citations both sides.' }
	];
	const mcp = `{
  "mcpServers": {
    "complianceiq": {
      "command": "uv",
      "args": ["run", "--directory", "<path>/complianceiq/backend",
               "python", "-m", "app.mcp_server"]
    }
  }
}`;
</script>

<svelte:head>
	<title>ComplianceIQ — prove compliance, clause by clause</title>
</svelte:head>

<section class="relative mx-auto flex max-w-7xl flex-col px-4 pt-6 pb-10 sm:px-8 lg:block lg:min-h-[600px] lg:pt-14">
	<div class="relative z-10 lg:max-w-[600px]">
		<p class="mb-6 inline-flex flex-wrap items-center gap-2 rounded-full border border-line bg-surface-2 py-1 pr-3 pl-1 text-xs text-fg-2">
			<span class="rounded-full bg-accent-gradient px-2 py-0.5 text-[11px] font-semibold text-on-accent">Agentic RAG</span>
			GDPR + RBI IT Governance · every finding cited both sides
		</p>
		<h1 class="text-[2.5rem] leading-[1.05] font-semibold tracking-[-0.035em] text-balance sm:text-6xl xl:text-[4.1rem]">
			Prove compliance, <span class="text-gradient">clause by clause.</span>
		</h1>
		<p class="mt-5 max-w-xl text-base text-pretty text-fg-2 sm:text-lg">
			ComplianceIQ extracts every obligation from a regulation, finds the policy clause that meets it, or proves there isn't one, and cites
			both sides verbatim. If it can't verify a claim, it abstains instead of guessing.
		</p>
		<div class="mt-8 flex flex-wrap gap-3">
			<a href="/analysis/demo" class="btn-primary !px-5 !py-3 !text-[15px]"><Icon name="play" size={15} /> Explore the demo analysis</a>
			<a href="/analyze" class="btn-secondary !px-5 !py-3 !text-[15px]"><Icon name="file" size={15} /> Analyze your policies</a>
		</div>

		<dl class="mt-10 grid grid-cols-2 gap-x-6 gap-y-5 sm:grid-cols-4" aria-label="Evaluation results">
			{#if metrics}
				{#each [[`${Math.round(metrics.status_accuracy * 100)}%`, 'status accuracy', 'covered / partial / conflict / gap on the gold set'], [`${Math.round(metrics.abstention_accuracy * 100)}%`, 'abstention accuracy', 'refuses fabricated obligations, answers real ones'], [metrics.recall_at_5.toFixed(2), 'recall@5', 'hybrid retrieval, regulation text as query'], [`${metrics.obligations}`, 'obligations analysed', 'GDPR + RBI vs 8 synthetic policies']] as [v, k, d] (k)}
					<div title={d}>
						<dt class="sr-only">{k}: {d}</dt>
						<dd><span class="block text-2xl font-semibold tracking-tight tabular-nums">{v}</span><span class="text-xs text-fg-3">{k}</span></dd>
					</div>
				{/each}
			{:else}
				{#each [0, 1, 2, 3] as i (i)}<div><div class="skeleton mb-1.5 h-7 w-16"></div><div class="skeleton h-3 w-20"></div></div>{/each}
			{/if}
		</dl>
		<a href="https://github.com/Ayush-191203/complianceiq#evaluation" target="_blank" rel="noopener" class="mt-3 inline-flex items-center gap-1 text-xs text-fg-3 hover:text-accent">
			Reproducible with <code class="font-mono">make eval</code> <Icon name="external" size={11} />
		</a>
	</div>

	<div class="relative order-first -mx-4 h-[260px] sm:mx-0 sm:h-[380px] lg:absolute lg:inset-y-0 lg:-right-6 lg:left-[46%] lg:h-auto">
		<div class="dot-grid absolute inset-0 [mask-image:radial-gradient(ellipse_at_center,#000_30%,transparent_70%)]"></div>
		{#if graph}
			<GraphScene data={graph} mode="hero" showLabels={false} />
			<div class="pointer-events-none absolute right-4 bottom-3 flex flex-wrap gap-2 text-[11px] text-fg-3">
				{#each [['covered', 'bg-covered'], ['partial', 'bg-partial'], ['conflict', 'bg-conflict'], ['gap', 'bg-gap']] as [k, c] (k)}
					<span class="flex items-center gap-1"><span class="size-2 rounded-full {c}"></span>{k}</span>
				{/each}
			</div>
		{/if}
	</div>
</section>

{#if featured}
	{@const f = featured.finding}
	<section class="mx-auto max-w-7xl px-4 py-10 sm:px-8" aria-labelledby="example">
		<h2 id="example" class="label mb-2">A real finding from the demo</h2>
		<p class="mb-6 max-w-2xl text-2xl font-semibold tracking-tight text-balance">
			Not "probably compliant". Here is the exact sentence that breaks the rule.
		</p>
		<div use:tilt={3} class="edge glass overflow-hidden rounded-2xl">
			<div class="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3">
				<StatusBadge status={f.status} />
				<span class="font-mono text-xs text-fg-3">{f.obligation.regulation.toUpperCase()} {f.obligation.ref}</span>
				<span class="text-sm font-medium">{f.obligation.text}</span>
			</div>
			<div class="grid lg:grid-cols-2">
				<div class="border-b border-line p-5 lg:border-r lg:border-b-0">
					<p class="label mb-2">Regulation says</p>
					<blockquote class="border-l-2 border-accent pl-3 text-[15px] leading-relaxed">“{f.obligation.quote}”</blockquote>
				</div>
				<div class="p-5">
					<p class="label mb-2">Policy {f.clause_refs.join(', ')} says</p>
					<blockquote class="border-l-2 border-conflict pl-3 text-[15px] leading-relaxed">“{f.policy_quote}”</blockquote>
				</div>
			</div>
			<p class="border-t border-line bg-surface-2/60 px-5 py-3 text-sm text-fg-2"><span class="font-semibold text-fg">Why:</span> {f.rationale}</p>
		</div>
	</section>
{/if}

<section class="mx-auto max-w-7xl px-4 py-12 sm:px-8" aria-labelledby="how">
	<h2 id="how" class="label mb-2">How it works</h2>
	<p class="mb-8 max-w-2xl text-2xl font-semibold tracking-tight text-balance">An agentic RAG loop with a refusal layer, not a chatbot.</p>
	<ol class="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
		{#each steps as s, i (s.title)}
			<li use:tilt class="glass relative rounded-xl p-5">
				<span class="mb-4 flex size-9 items-center justify-center rounded-lg bg-accent-soft text-accent-text"><Icon name={s.icon} size={16} /></span>
				<p class="font-mono text-[11px] text-fg-3">0{i + 1}</p>
				<p class="mt-1 font-semibold">{s.title}</p>
				<p class="mt-1.5 text-sm leading-relaxed text-fg-2">{s.body}</p>
			</li>
		{/each}
	</ol>
</section>

<section class="mx-auto grid max-w-7xl gap-6 px-4 py-10 sm:px-8 lg:grid-cols-2" aria-labelledby="mcp">
	<div>
		<h2 id="mcp" class="label mb-2">Model Context Protocol</h2>
		<p class="text-2xl font-semibold tracking-tight text-balance">Ask Claude about your compliance gaps.</p>
		<p class="mt-3 text-fg-2">
			An MCP server exposes <code class="font-mono text-sm">obligation_search</code>, <code class="font-mono text-sm">policy_lookup</code> and
			<code class="font-mono text-sm">gap_report</code>, so Claude Desktop can answer "which GDPR obligations do our policies conflict with?" with
			cited findings.
		</p>
	</div>
	<pre class="glass overflow-x-auto rounded-xl p-4 font-mono text-xs leading-relaxed text-fg-2"><code>{mcp}</code></pre>
</section>
