<script lang="ts">
	import './layout.css';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { server, theme } from '#lib/app.svelte.ts';
	import Icon from '#lib/components/Icon.svelte';
	import Logo from '#lib/components/Logo.svelte';
	import ServerBanner from '#lib/components/ServerBanner.svelte';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();
	let menu = $state(false);

	onMount(() => {
		theme.init();
		server.ensure();
	});
	$effect(() => {
		void page.url.pathname;
		menu = false;
	});

	const links = [
		{ href: '/', label: 'Overview' },
		{ href: '/analysis/demo', label: 'Demo analysis' },
		{ href: '/analyze', label: 'Analyze your policies' }
	];
	const active = (href: string) => (href === '/' ? page.url.pathname === '/' : page.url.pathname.startsWith(href));
</script>

<svelte:head>
	<title>ComplianceIQ</title>
</svelte:head>

<a href="#main" class="sr-only z-50 rounded-md bg-accent px-3 py-2 text-on-accent focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
	>Skip to content</a
>

<header class="no-print sticky top-0 z-40 px-3 pt-3 sm:px-5">
	<nav class="glass blur-backdrop mx-auto flex max-w-7xl items-center gap-2 rounded-2xl px-3 py-2 sm:px-4" aria-label="Main">
		<a href="/" class="mr-2 flex items-center gap-2.5">
			<Logo size={30} />
			<span class="text-[15px] font-semibold tracking-tight">ComplianceIQ</span>
		</a>
		<div class="hidden items-center gap-1 md:flex">
			{#each links as l (l.href)}
				<a
					href={l.href}
					class="rounded-lg px-3 py-1.5 text-sm font-medium transition-colors {active(l.href) ? 'bg-surface-3 text-fg' : 'text-fg-2 hover:text-fg'}"
					aria-current={active(l.href) ? 'page' : undefined}>{l.label}</a
				>
			{/each}
		</div>
		<div class="ml-auto flex items-center gap-1.5">
			<a href="https://github.com/Ayush-191203/complianceiq" target="_blank" rel="noopener" class="btn-ghost !px-2" aria-label="Source code on GitHub">
				<Icon name="github" />
			</a>
			<button
				class="relative inline-flex h-8 w-14 items-center rounded-full border border-line bg-surface-2 p-0.5"
				onclick={() => theme.toggle()}
				aria-label="Switch to {theme.value === 'dark' ? 'light' : 'dark'} theme"
			>
				<span class="flex size-7 items-center justify-center rounded-full bg-surface-solid shadow-md transition-transform duration-300 {theme.value === 'dark' ? 'translate-x-6' : ''}">
					<Icon name={theme.value === 'dark' ? 'moon' : 'sun'} size={14} />
				</span>
			</button>
			<button class="btn-ghost !px-2 md:hidden" onclick={() => (menu = !menu)} aria-label="Menu" aria-expanded={menu}>
				<Icon name="menu" size={18} />
			</button>
		</div>
	</nav>
	{#if menu}
		<div class="mx-auto mt-2 max-w-7xl animate-rise rounded-2xl border border-line bg-surface-solid p-2 shadow-lg md:hidden">
			{#each links as l (l.href)}
				<a href={l.href} class="block rounded-lg px-3 py-2.5 text-sm font-medium {active(l.href) ? 'bg-surface-3' : ''}">{l.label}</a>
			{/each}
		</div>
	{/if}
</header>

<ServerBanner />
<main id="main">
	{@render children()}
</main>

<footer class="no-print mx-auto mt-16 max-w-7xl px-4 pb-10 text-xs text-fg-3 sm:px-8">
	<div class="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-6">
		<p>Personal project · regulations from official public sources · company policies are <span class="font-semibold">synthetic</span> (fictional "Acme Pay") · not legal advice</p>
		<p>Built by <a class="underline hover:text-fg" href="https://www.linkedin.com/in/ayushtikone19" target="_blank" rel="noopener">Ayush Tikone</a></p>
	</div>
</footer>
