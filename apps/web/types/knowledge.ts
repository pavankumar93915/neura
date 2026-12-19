/**
 * Knowledge Types
 *
 * Purpose: TypeScript type definitions for RAG knowledge base
 */

export interface Collection {
  id: string;
  name: string;
  description?: string;
  embedding_model: string;
  vector_size: number;
  document_count: number;
  vector_count: number;
  status: 'active' | 'processing' | 'error' | 'inactive';
  created_at: Date;
  updated_at: Date;
}

export interface Document {
  id: string;
  collection_id: string;
  name: string;
  content: string;
  content_vector?: number[];
  metadata?: Record<string, any>;
  created_at: Date;
  updated_at: Date;
}

export interface SearchResult {
  document_id: string;
  score: number;
  content: string;
  metadata?: Record<string, any>;
}

export interface KnowledgeQuery {
  query: string;
  collection_ids?: string[];
  top_k?: number;
  include_metadata?: boolean;
}