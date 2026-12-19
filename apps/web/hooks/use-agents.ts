/**
 * Agents Hook - Manage agent state
 *
 * Purpose: Handle agent CRUD operations and WebSocket connections
 * How it connects: API endpoint /api/v1/agents
 * What breaks if removed: No agent state management
 */

import { useState, useEffect, useCallback } from 'react';
import { Agent } from '@/types/agent';

export function useAgents() {
  const [agents, setAgentsState] = useState<Agent[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchAgents = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await fetch('/api/v1/agents');
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data = await response.json();
      setAgentsState(data.agents || []);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch agents');
    } finally {
      setIsLoading(false);
    }
  }, []);

  const createAgent = useCallback(async (agentData: Partial<Agent>): Promise<Agent> => {
    setError(null);

    try {
      const response = await fetch('/api/v1/agents', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(agentData),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      const newAgent = data.agent;
      setAgentsState(prev => [...prev, newAgent]);
      return newAgent;
    } catch (err: any) {
      setError(err.message || 'Failed to create agent');
      throw err;
    }
  }, []);

  const controlAgent = useCallback(async (agentId: string, action: 'start' | 'pause' | 'stop'): Promise<void> => {
    setError(null);

    try {
      const response = await fetch(`/api/v1/agents/${agentId}/${action}`, {
        method: 'POST',
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      // Update local state
      setAgentsState(prev => prev.map(agent =>
        agent.id === agentId
          ? { ...agent, status: action === 'start' ? 'running' : action }
          : agent
      ));
    } catch (err: any) {
      setError(err.message || `Failed to ${action} agent`);
      throw err;
    }
  }, []);

  const deleteAgent = useCallback(async (agentId: string): Promise<void> => {
    setError(null);

    try {
      const response = await fetch(`/api/v1/agents/${agentId}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      setAgentsState(prev => prev.filter(agent => agent.id !== agentId));
    } catch (err: any) {
      setError(err.message || 'Failed to delete agent');
      throw err;
    }
  }, []);

  useEffect(() => {
    fetchAgents();
  }, [fetchAgents]);

  return {
    agents,
    isLoading,
    error,
    fetchAgents,
    createAgent,
    controlAgent,
    deleteAgent,
  };
}