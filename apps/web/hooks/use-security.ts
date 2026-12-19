/**
 * Security Hook - Manage security audit logs and policies
 *
 * Purpose: Handle audit logging and security policy management
 * How it connects: API endpoint /api/v1/security/audit, /api/v1/security/policies
 * What breaks if removed: No security state management
 */

import { useState, useCallback } from 'react';
import { AuditLog, SecurityPolicy } from '@/types/security';

export function useSecurity() {
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [policies, setPolicies] = useState<SecurityPolicy[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchAuditLogs = useCallback(async (params?: {
    limit?: number;
    category?: string;
    severity?: string;
  }) => {
    setIsLoading(true);
    setError(null);

    try {
      const queryParams = new URLSearchParams();
      if (params?.limit) queryParams.append('limit', params.limit.toString());
      if (params?.category) queryParams.append('category', params.category);
      if (params?.severity) queryParams.append('severity', params.severity);

      const response = await fetch(`/api/v1/security/audit?${queryParams}`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data = await response.json();

      const logs: AuditLog[] = data.logs.map((item: any) => ({
        id: item.id,
        timestamp: new Date(item.timestamp),
        user_id: item.user_id,
        action: item.action,
        tool_name: item.tool_name,
        file_path: item.file_path,
        category: item.category,
        result: item.result,
        severity: item.severity,
        details: item.details,
      }));

      setAuditLogs(logs);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch audit logs');
    } finally {
      setIsLoading(false);
    }
  }, []);

  const fetchPolicies = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await fetch('/api/v1/security/policies');
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data = await response.json();

      const policyList: SecurityPolicy[] = data.policies.map((item: any) => ({
        id: item.id,
        name: item.name,
        description: item.description,
        enabled: item.enabled,
        allowed_tools: item.allowed_tools,
        allowed_domains: item.allowed_domains,
        max_tokens: item.max_tokens,
        rate_limit: item.rate_limit,
        created_at: new Date(item.created_at),
        updated_at: new Date(item.updated_at),
      }));

      setPolicies(policyList);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch policies');
    } finally {
      setIsLoading(false);
    }
  }, []);

  const createPolicy = useCallback(async (policyData: Partial<SecurityPolicy>): Promise<SecurityPolicy> => {
    setError(null);

    try {
      const response = await fetch('/api/v1/security/policies', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(policyData),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      const newPolicy: SecurityPolicy = {
        id: data.id,
        name: data.name,
        description: data.description,
        enabled: data.enabled,
        allowed_tools: data.allowed_tools,
        allowed_domains: data.allowed_domains,
        max_tokens: data.max_tokens,
        rate_limit: data.rate_limit,
        created_at: new Date(data.created_at),
        updated_at: new Date(data.updated_at),
      };

      setPolicies(prev => [...prev, newPolicy]);
      return newPolicy;
    } catch (err: any) {
      setError(err.message || 'Failed to create policy');
      throw err;
    }
  }, []);

  const updatePolicy = useCallback(async (policyId: string, updates: Partial<SecurityPolicy>): Promise<SecurityPolicy> => {
    setError(null);

    try {
      const response = await fetch(`/api/v1/security/policies/${policyId}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(updates),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      const updatedPolicy: SecurityPolicy = {
        id: data.id,
        name: data.name,
        description: data.description,
        enabled: data.enabled,
        allowed_tools: data.allowed_tools,
        allowed_domains: data.allowed_domains,
        max_tokens: data.max_tokens,
        rate_limit: data.rate_limit,
        created_at: new Date(data.created_at),
        updated_at: new Date(data.updated_at),
      };

      setPolicies(prev => prev.map(p => p.id === policyId ? updatedPolicy : p));
      return updatedPolicy;
    } catch (err: any) {
      setError(err.message || 'Failed to update policy');
      throw err;
    }
  }, []);

  const deletePolicy = useCallback(async (policyId: string): Promise<void> => {
    setError(null);

    try {
      const response = await fetch(`/api/v1/security/policies/${policyId}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      setPolicies(prev => prev.filter(p => p.id !== policyId));
    } catch (err: any) {
      setError(err.message || 'Failed to delete policy');
      throw err;
    }
  }, []);

  return {
    auditLogs,
    policies,
    isLoading,
    error,
    fetchAuditLogs,
    fetchPolicies,
    createPolicy,
    updatePolicy,
    deletePolicy,
  };
}