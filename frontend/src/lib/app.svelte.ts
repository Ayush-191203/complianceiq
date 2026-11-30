/** App-wide singletons: server wake state and theme. */
import { api } from './api';

type ServerState = 'unknown' | 'checking' | 'waking' | 'ready' | 'down';

class Server {
	state = $state<ServerState>('unknown');
	wakingSince = $state<number | null>(null);
	llmConfigured = $state(true);
	private started = false;

	/** Pings /health. A sleeping Render free instance takes ~30-60 s to answer the first request. */
	async ensure() {
		if (this.started) return;
		this.started = true;
		this.state = 'checking';
		const slow = setTimeout(() => {
			if (this.state === 'checking') {
				this.state = 'waking';
				this.wakingSince = Date.now();
			}
		}, 1500);
		const deadline = Date.now() + 120_000;
		while (Date.now() < deadline) {
			try {
				const h = await api.health();
				if (h.status !== 'ok') throw new Error('starting');
				clearTimeout(slow);
				this.llmConfigured = h.llm_configured;
				this.state = 'ready';
				return;
			} catch {
				if (this.state === 'checking') {
					this.state = 'waking';
					this.wakingSince ??= Date.now();
				}
				await new Promise((r) => setTimeout(r, 2500));
			}
		}
		this.state = 'down';
		this.started = false;
	}
}
export const server = new Server();

type Theme = 'light' | 'dark';
class ThemeStore {
	value = $state<Theme>('dark');
	init() {
		this.value = document.documentElement.classList.contains('dark') ? 'dark' : 'light';
	}
	toggle() {
		this.value = this.value === 'dark' ? 'light' : 'dark';
		document.documentElement.classList.toggle('dark', this.value === 'dark');
		try {
			localStorage.setItem('theme', this.value);
		} catch {
			/* storage blocked */
		}
	}
}
export const theme = new ThemeStore();
