/**
 * Agent Types
 *
 * Purpose: TypeScript type definitions for agents
 */

export interface Agent {
  id: string;
  name: string;
  description?: string;
  model?: string;
  system_prompt?: string;
  temperature?: number;
  max_tokens?: number;
  max_context_tokens?: number;
  capabilities: string[];
  status: 'running' | 'stopped' | 'paused' | 'error' | 'creating' | 'deleting';
  running_tasks?: number;
  cpu_usage?: number;
  memory_usage?: number;
  created_at: Date;
  updated_at: Date;
}