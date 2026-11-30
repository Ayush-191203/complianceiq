<script lang="ts">
	import { STATUS_META, type Status } from '#lib/types.ts';
	let { status, size = 'sm' }: { status: Status; size?: 'xs' | 'sm' } = $props();
	const cls: Record<Status, string> = {
		covered: 'text-covered bg-covered/12 border-covered/30',
		partial: 'text-partial bg-partial/12 border-partial/35',
		gap: 'text-gap bg-gap/12 border-gap/35',
		conflict: 'text-conflict bg-conflict/12 border-conflict/35',
		abstain: 'text-abstain bg-abstain/12 border-abstain/30'
	};
</script>

<span
	class="inline-flex items-center gap-1.5 rounded-full border font-semibold {cls[status]} {size === 'xs'
		? 'px-1.5 py-px text-[10px]'
		: 'px-2 py-0.5 text-xs'}"
	title={STATUS_META[status].hint}
>
	<span class="size-1.5 rounded-full bg-current"></span>{STATUS_META[status].label}
</span>
