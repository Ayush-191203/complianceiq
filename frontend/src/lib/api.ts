import type { Bundle, CorpusInfo } from './types';

export const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/$/, '');

export class ApiError extends Error {
	constructor(
		public status: number,
		message: string
	) {
		super(message);
	}
}

async function req<T>(path: string, init?: RequestInit & { timeoutMs?: number }): Promise<T> {
	const ctrl = new AbortController();
	const timer = setTimeout(() => ctrl.abort(), init?.timeoutMs ?? 30000);
	try {
		const isForm = init?.body instanceof FormData;
		const r = await fetch(`${API_URL}${path}`, {
			...init,
			signal: ctrl.signal,
			headers: isForm ? init?.headers : { 'content-type': 'application/json', ...(init?.headers ?? {}) }
		});
		if (!r.ok) {
			let msg = `Request failed (${r.status})`;
			try {
				const body = await r.json();
				if (typeof body.detail === 'string') msg = body.detail;
				else if (Array.isArray(body.detail)) msg = body.detail.map((d: { msg: string }) => d.msg).join('; ');
			} catch {
				/* not json */
			}
			throw new ApiError(r.status, msg);
		}
		return (await r.json()) as T;
	} catch (e) {
		if (e instanceof ApiError) throw e;
		if ((e as Error).name === 'AbortError') throw new ApiError(0, 'The server took too long to respond.');
		throw new ApiError(0, 'Could not reach the server.');
	} finally {
		clearTimeout(timer);
	}
}

export interface UploadInfo {
	id: string;
	title: string;
	kind: 'policy' | 'regulation';
	chunks: number;
	tables: number;
	sections: string[];
}

export const api = {
	health: () => req<{ status: string; llm_configured: boolean }>('/health', { timeoutMs: 4000 }),
	corpus: () => req<CorpusInfo>('/api/corpus'),
	/** The recorded demo ships as a static file: instant, works even while the API sleeps. */
	demo: async (): Promise<Bundle> => {
		const r = await fetch('/demo/bundle.json');
		if (!r.ok) throw new ApiError(r.status, 'Demo dataset missing');
		return r.json();
	},
	analysis: (id: string) => req<Partial<Bundle> & { analysis: Bundle['analysis'] }>(`/api/analyses/${encodeURIComponent(id)}`),
	start: (body: { regulation_ids: string[]; sections: Record<string, string[]>; policy_ids: string[] }) =>
		req<{ id: string; status: string }>('/api/analyses', { method: 'POST', body: JSON.stringify(body) }),
	upload: (file: File, kind: 'policy' | 'regulation') => {
		const fd = new FormData();
		fd.append('file', file);
		fd.append('kind', kind);
		return req<UploadInfo>('/api/uploads', { method: 'POST', body: fd, timeoutMs: 90000 });
	},
	eventsUrl: (id: string, after = -1) => `${API_URL}/api/analyses/${encodeURIComponent(id)}/events?after=${after}`,
	checklistCsvUrl: (id: string) => `${API_URL}/api/analyses/${encodeURIComponent(id)}/checklist.csv`
};
