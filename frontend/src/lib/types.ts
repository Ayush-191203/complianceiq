export type Status = 'covered' | 'partial' | 'gap' | 'conflict' | 'abstain';

export interface Usage {
	prompt_tokens: number;
	completion_tokens: number;
	llm_calls: number;
	cost_usd: number;
}

export interface Obligation {
	id: string;
	regulation: string;
	ref: string;
	text: string;
	quote: string;
	chunk_id: string;
	topic: string;
	modality: 'must' | 'should' | 'may';
	quote_verified: boolean;
}

export interface RetrievedClause {
	chunk_id: string;
	ref: string;
	doc_title: string;
	text: string;
	score: number;
	rank: number;
}

export interface Finding {
	obligation: Obligation;
	status: Status;
	clause_refs: string[];
	policy_quote: string;
	policy_quote_verified: boolean;
	rationale: string;
	confidence: number;
	remediation: string;
	abstain_reason: string;
	retrieved: RetrievedClause[];
	rewrites: string[];
	usage: Usage;
}

export interface Analysis {
	id: string;
	created_at: string;
	status: 'queued' | 'extracting' | 'analyzing' | 'done' | 'failed';
	regulation_ids: string[];
	policy_ids: string[];
	obligations: Obligation[];
	findings: Finding[];
	usage: Usage;
	error: string | null;
	is_demo: boolean;
	latency_s: number | null;
}

export interface Summary {
	counts: Record<Status, number>;
	obligations: number;
	coverage_score: number;
	usage: Usage;
}

export interface GraphNode {
	id: string;
	kind: 'regulation' | 'policy' | 'section' | 'obligation' | 'clause';
	label: string;
	status?: Status;
	text?: string;
	doc?: string;
	regulation?: string;
	topic?: string;
	x: number;
	y: number;
	z: number;
	degree: number;
}

export interface GraphPayload {
	nodes: GraphNode[];
	links: { source: string; target: string; rel: string; weight: number }[];
	stats: {
		most_loaded_clauses?: { clause: string; obligations: number }[];
		sections_without_support?: string[];
		components?: number;
	};
}

export interface ChecklistRow {
	priority: 'P1' | 'P2';
	status: Status;
	regulation: string;
	reference: string;
	obligation: string;
	regulation_quote: string;
	policy_clauses: string;
	policy_quote: string;
	owner_document: string;
	action: string;
	rationale: string;
}

export interface RegChunk {
	ref: string;
	section: string;
	text: string;
}

export interface Bundle {
	analysis: Analysis;
	summary: Summary;
	graph: GraphPayload;
	checklist: ChecklistRow[];
	reg_chunks: Record<string, RegChunk>;
}

export interface CorpusInfo {
	regulations: { id: string; title: string; source: string; paragraphs: number; sections: string[] }[];
	policies: { id: string; title: string; synthetic: boolean; clauses: number }[];
}

export const STATUS_META: Record<Status, { label: string; hint: string }> = {
	covered: { label: 'Covered', hint: 'Policy meets the obligation' },
	partial: { label: 'Partial', hint: 'Addressed, but an element is missing or weaker' },
	conflict: { label: 'Conflict', hint: 'Policy contradicts the obligation' },
	gap: { label: 'Gap', hint: 'No policy clause addresses it' },
	abstain: { label: 'Abstained', hint: 'Could not be verified, so no claim is made' }
};
export const STATUSES: Status[] = ['conflict', 'gap', 'partial', 'covered', 'abstain'];
