const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type SearchMode = "fts" | "vector" | "hybrid";

export interface SearchResult {
  chunk_id: string;
  version_id: string;
  document_id: string;
  title: string;
  doc_type: string;
  clause_path: string;
  snippet: string;
  score: number;
  text: string;
}

export interface SearchResponse {
  results: SearchResult[];
  total: number;
  limit: number;
  offset: number;
}

export interface Citation {
  index: number;
  chunk_id: string;
  version_id: string;
  document_id: string;
  title: string;
  clause_path: string;
  snippet: string;
  score: number;
}

export interface AskRequest {
  tenant_id: string;
  question: string;
  limit?: number;
  mode?: SearchMode;
  doc_type?: string | null;
  version_id?: string | null;
  stream?: boolean;
}

export interface AskResponse {
  answer: string;
  citations: Citation[];
  insufficient_evidence: boolean;
}

export interface HealthResponse {
  status: string;
}

export async function checkHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_URL}/health`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) throw new Error("Health check failed");
  return res.json();
}

export async function searchChunks(params: {
  tenant_id: string;
  q: string;
  limit?: number;
  offset?: number;
  doc_type?: string | null;
  version_id?: string | null;
  mode?: SearchMode;
}): Promise<SearchResponse> {
  const searchParams = new URLSearchParams();
  searchParams.set("tenant_id", params.tenant_id);
  searchParams.set("q", params.q);
  if (params.limit) searchParams.set("limit", params.limit.toString());
  if (params.offset) searchParams.set("offset", params.offset.toString());
  if (params.doc_type) searchParams.set("doc_type", params.doc_type);
  if (params.version_id) searchParams.set("version_id", params.version_id);
  if (params.mode) searchParams.set("mode", params.mode);

  const res = await fetch(`${API_URL}/search?${searchParams.toString()}`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) throw new Error("Search failed");
  return res.json();
}

export async function askQuestion(request: AskRequest): Promise<AskResponse> {
  const res = await fetch(`${API_URL}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...request, stream: false }),
  });
  if (!res.ok) throw new Error("Ask failed");
  return res.json();
}

export type SSEEventType = "citations" | "token" | "done" | "error";

export interface SSEEvent {
  type: SSEEventType;
  data: unknown;
}

export function parseSSEStream(
  stream: ReadableStream<Uint8Array>,
  onEvent: (event: SSEEvent) => void
): Promise<void> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  return new Promise((resolve, reject) => {
    function process() {
      reader.read().then(({ done, value }) => {
        if (done) {
          resolve();
          return;
        }
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("event: ")) {
            const type = line.slice(7).trim() as SSEEventType;
            // Next line should be data:
          } else if (line.startsWith("data: ")) {
            const dataStr = line.slice(6).trim();
            try {
              const data = JSON.parse(dataStr);
              // We need to track the last event type
              // For simplicity, we'll parse the event from the buffer
            } catch {
              // Ignore parse errors
            }
          }
        }
        process();
      }).catch(reject);
    }
    process();
  });
}

export async function* streamAskQuestion(
  request: AskRequest
): AsyncGenerator<SSEEvent, void, unknown> {
  const res = await fetch(`${API_URL}/ask/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...request, stream: true }),
  });

  if (!res.ok) {
    throw new Error("Stream ask failed");
  }

  if (!res.body) {
    throw new Error("No response body");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let currentEventType: SSEEventType | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (trimmed.startsWith("event: ")) {
        currentEventType = trimmed.slice(7).trim() as SSEEventType;
      } else if (trimmed.startsWith("data: ") && currentEventType) {
        const dataStr = trimmed.slice(6).trim();
        try {
          const data = JSON.parse(dataStr);
          yield { type: currentEventType, data };
        } catch {
          // Ignore parse errors
        }
        currentEventType = null;
      }
    }
  }
}