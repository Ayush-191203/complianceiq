<script lang="ts">
	let { size = 32 }: { size?: number } = $props();
</script>

<!-- shield + linked nodes: obligations proven against controls -->
<span
	class="relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-[30%] bg-accent-gradient shadow-glow"
	style="width:{size}px;height:{size}px"
	aria-hidden="true"
>
	<svg viewBox="0 0 32 32" width={size * 0.74} height={size * 0.74} fill="none">
		<path d="M16 4.5 7 8v7.5c0 5.6 3.9 9.9 9 12 5.1-2.1 9-6.4 9-12V8l-9-3.5z" stroke="white" stroke-opacity=".9" stroke-width="1.7" stroke-linejoin="round" />
		<path d="M11.5 16.2l3.2 3.2 6-6.4" stroke="white" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
	</svg>
	<span class="absolute inset-0 bg-[radial-gradient(circle_at_30%_20%,rgb(255_255_255/.35),transparent_55%)]"></span>
</span>
