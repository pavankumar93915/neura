/**
 * Security Types
 *
 * Purpose: TypeScript type definitions for security events and policies
 */

export type ActionType = 'allow' | 'block' | 'warn';
export type SeverityLevel = 'low' | 'medium' | 'high' | 'critical';
export type Category = 'tool_use' | 'file_access' | 'web_search' | 'system' | 'authentication';

export interface AuditLog {
  id: string;
  timestamp: Date;
  user_id?: string;
  session_id?: string;
  action: string;
  tool_name?: string;
  file_path?: string;
  url?: string;
  category: Category;
  result: ActionType;
  severity: SeverityLevel;
  details?: Record<string, any>;
  blocked_reason?: string;
}

export interface SecurityPolicy {
  id: string;
  name: string;
  description?: string;
  enabled: boolean;
  allowed_tools: string[];
  blocked_tools: string[];
  allowed_domains: string[];
  blocked_domains: string[];
  max_tokens: number;
  rate_limit: number;
  created_at: Date;
  updated_at: Date;
}

export interface ToolRequest {
  tool_name: string;
  arguments: Record<string, any>;
  user_id?: string;
  session_id?: string;
}

export interface ToolResponse {
  allowed: boolean;
  reason?: string;
  result?: any;
  error?: string;
}