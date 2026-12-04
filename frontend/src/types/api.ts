export type UUID = string;

export type DocumentStatus =
  | "queued"
  | "processing"
  | "ready"
  | "failed";

export type MessageStatus =
  | "pending"
  | "completed"
  | "failed"
  | "cancelled";

export type MessageRole = "user" | "assistant";

export interface User {
  id: UUID;
  email: string;
  created_at: string;
}

export interface Workspace {
  id: UUID;
  user_id: UUID;
  name: string;
  created_at: string;
  updated_at: string;
}

export interface DocumentItem {
  id: UUID;
  workspace_id: UUID;
  filename: string;
  file_type: string;
  file_size: number;
  status: DocumentStatus;
  error_reason: string | null;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentUploadResponse {
  document_id: UUID;
  filename: string;
  status: DocumentStatus;
  duplicate: boolean;
}

export interface Citation {
  index: number;
  chunk_id: UUID;
  document_id: UUID;
  filename: string;
  content: string;
  source_metadata: Record<string, unknown>;
  score: number;
  vector_score?: number | null;
}

export interface TokenUsage {
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
  reasoning_tokens?: number | null;
}

export interface MessageMetrics {
  prompt_version?: string;
  rewrite_ms?: number;
  retrieval_ms?: number;
  generation_ms?: number;
  ttft_ms?: number | null;
  total_ms?: number;
  top_similarity?: number | null;
  context_top_similarity?: number | null;
  citation_count?: number;
  citation_valid?: boolean;
  refused?: boolean;
  token_usage?: TokenUsage | null;
  finish_reason?: string | null;
  question_injection_flags?: string[];
  source_injection_count?: number;

  [key: string]: unknown;
}

export interface Message {
  id: UUID;
  conversation_id: UUID;
  role: MessageRole;
  content: string;
  status: MessageStatus;
  sources: Citation[];
  provider: string | null;
  model: string | null;
  fallback_used: boolean;
  metrics: MessageMetrics;
  created_at: string;
  updated_at: string;
}

export interface Conversation {
  id: UUID;
  workspace_id: UUID;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: Message[];
}

export interface ChatRequest {
  question: string;
  conversation_id?: UUID | null;
}

export type ChatEvent =
  | {
      type: "meta";
      conversation_id: UUID;
      user_message_id: UUID;
      assistant_message_id: UUID;
      status: MessageStatus;
    }
  | {
      type: "token";
      text: string;
    }
  | {
      type: "replace";
      text: string;
    }
  | {
      type: "sources";
      sources: Citation[];
    }
  | {
      type: "done";
      conversation_id: UUID;
      message_id: UUID;
      status: MessageStatus;
      provider: string | null;
      model: string | null;
      fallback_used: boolean;
      refused: boolean;
      citation_valid: boolean;
      metrics: MessageMetrics;
    }
  | {
      type: "error";
      conversation_id?: UUID;
      message_id?: UUID;
      message: string;
    };

export interface SearchResult {
  chunk_id: UUID;
  document_id: UUID;
  filename: string;
  chunk_index: number;
  content: string;
  source_metadata: Record<string, unknown>;
  score: number;
  vector_score?: number | null;
  keyword_score?: number | null;
  vector_rank?: number | null;
  keyword_rank?: number | null;
}

export interface SearchResponse {
  query: string;
  mode: "semantic" | "keyword" | "hybrid";
  result_count: number;
  duration_ms: number;
  top_vector_similarity?: number | null;
  results: SearchResult[];
}