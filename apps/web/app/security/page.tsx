/**
 * Security Page - Security policy enforcement and audit logging
 *
 * Purpose: Monitor and manage security policies, audit logs, and access controls
 * How it connects: API endpoint /api/v1/security/audit, /api/v1/security/policies
 * What breaks if removed: No security monitoring interface
 */

'use client';

import { useState } from 'react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import {
  Shield,
  Lock,
  Key,
  AlertCircle,
  CheckCircle,
  Users,
  Globe,
  Database,
  Send,
  FileSpreadsheet,
  Clock,
  Filter,
  Search
} from 'lucide-react';
import { useSecurity } from '@/hooks/use-security';
import { AuditLog, SecurityPolicy } from '@/types/security';

export default function SecurityPage() {
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [policies, setPolicies] = useState<SecurityPolicy[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string>('all');

  const { isLoading, error, auditLogs: apiAuditLogs, policies: apiPolicies, fetchAuditLogs, fetchPolicies } = useSecurity();

  // Load data
  const displayLogs = auditLogs.length > 0 ? auditLogs : (apiAuditLogs || []);
  const displayPolicies = policies.length > 0 ? policies : (apiPolicies || []);

  const handleSearch = (query: string) => {
    setSearchQuery(query);
  };

  const handleFilter = (category: string) => {
    setSelectedCategory(category);
  };

  // Fallback stats
  const getStats = () => {
    const totalLogs = displayLogs.length;
    const blocked = displayLogs.filter(l => l.action === 'block' || l.result === 'blocked').length;
    const allowed = displayLogs.filter(l => l.result === 'allowed' || l.action === 'allow').length;
    const highSeverity = displayLogs.filter(l => l.severity === 'high' || l.severity === 'critical').length;

    return { totalLogs, blocked, allowed, highSeverity };
  };

  const stats = getStats();

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Security Center</h1>
          <p className="text-muted-foreground">
            Monitor policy enforcement and audit trail
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm">
            <FileSpreadsheet className="h-4 w-4 mr-2" />
            Export Logs
          </Button>
        </div>
      </div>

      {/* Security Overview */}
      <div className="grid gap-4 md:grid-cols-4">
        <SecurityStatsCard
          title="Total Events"
          value={stats.totalLogs}
          icon={Clock}
          trend="+15%"
        />
        <SecurityStatsCard
          title="Blocked Actions"
          value={stats.blocked}
          icon={Shield}
          trend="-3%"
          className="border-destructive"
        />
        <SecurityStatsCard
          title="Allowed Actions"
          value={stats.allowed}
          icon={CheckCircle}
          trend="+8%"
        />
        <SecurityStatsCard
          title="High Severity"
          value={stats.highSeverity}
          icon={AlertCircle}
          trend="-12%"
          className="border-destructive"
        />
      </div>

      {/* Security Policy Status */}
      <Card>
        <CardHeader>
          <CardTitle>Security Status</CardTitle>
          <CardDescription>
            Real-time view of policy enforcement
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3">
            <SecurityStatusItem
              title="Tool Guarding"
              status="enforced"
              description="All tool calls are validated"
              icon={Key}
            />
            <SecurityStatusItem
              title="RBAC"
              status="active"
              description="Role-based access control"
              icon={Users}
            />
            <SecurityStatusItem
              title="Audit Logging"
              status="enabled"
              description="All actions logged to database"
              icon={Database}
            />
          </div>
        </CardContent>
      </Card>

      {/* Security Policies */}
      <Card>
        <CardHeader>
          <CardTitle>Active Policies</CardTitle>
          <CardDescription>
            Security rules currently enforced
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {displayPolicies.length === 0 ? (
              <div className="text-center py-8 text-muted-foreground">
                No policies configured
              </div>
            ) : (
              displayPolicies.map(policy => (
                <PolicyCard key={policy.id} policy={policy} />
              ))
            )}
          </div>
        </CardContent>
      </Card>

      {/* Audit Logs */}
      <Card>
        <CardHeader>
          <CardTitle>Audit Trail</CardTitle>
          <CardDescription>
            Recent security events
          </CardDescription>
        </CardHeader>
        <CardContent>
          {/* Search and Filters */}
          <div className="flex items-center gap-4 mb-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Search events..."
                value={searchQuery}
                onChange={(e) => handleSearch(e.target.value)}
                className="pl-10"
              />
            </div>

            <div className="flex items-center gap-2">
              <Filter className="h-4 w-4 text-muted-foreground" />
              <select
                className="border rounded px-2 py-1 text-sm"
                value={selectedCategory}
                onChange={(e) => handleFilter(e.target.value)}
              >
                <option value="all">All Categories</option>
                <option value="tool_use">Tool Use</option>
                <option value="file_access">File Access</option>
                <option value="web_search">Web Search</option>
                <option value="system">System</option>
              </select>
            </div>
          </div>

          {/* Logs Table */}
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b">
                  <th className="text-left p-2">Time</th>
                  <th className="text-left p-2">Action</th>
                  <th className="text-left p-2">Resource</th>
                  <th className="text-left p-2">Category</th>
                  <th className="text-left p-2">Result</th>
                  <th className="text-left p-2">Severity</th>
                </tr>
              </thead>
              <tbody>
                {displayLogs.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center py-8 text-muted-foreground">
                      No audit events recorded
                    </td>
                  </tr>
                ) : (
                  displayLogs.slice(0, 10).map(log => (
                    <AuditRow key={log.id} log={log} />
                  ))
                )}
              </tbody>
            </table>
          </div>

          {displayLogs.length > 10 && (
            <div className="mt-4 flex justify-center">
              <Button variant="outline" size="sm">
                Load More
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Security Recommendations */}
      <Card variant="outline">
        <CardHeader>
          <CardTitle>Security Recommendations</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2 text-sm">
            <li className="flex items-start gap-2">
              <AlertCircle className="h-4 w-4 text-yellow-500 mt-0.5" />
              <span>Consider enabling 2FA for admin accounts</span>
            </li>
            <li className="flex items-start gap-2">
              <AlertCircle className="h-4 w-4 text-yellow-500 mt-0.5" />
              <span>Review tool access permissions quarterly</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle className="h-4 w-4 text-green-500 mt-0.5" />
              <span>Audit logging is properly configured</span>
            </li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}

function SecurityStatsCard({
  title,
  value,
  icon: Icon,
  className,
  trend
}: {
  title: string;
  value: number | string;
  icon: React.ElementType;
  className?: string;
  trend?: string;
}) {
  return (
    <Card className={className}>
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="text-sm font-medium">{title}</CardTitle>
        <Icon className="h-4 w-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value}</div>
        {trend && (
          <p className="text-xs text-muted-foreground">
            {trend} this month
          </p>
        )}
      </CardContent>
    </Card>
  );
}

interface SecurityStatusItemProps {
  title: string;
  status: 'active' | 'enforced' | 'disabled' | 'error';
  description: string;
  icon: React.ElementType;
}

function SecurityStatusItem({ title, status, description, icon: Icon }: SecurityStatusItemProps) {
  const getStatusColor = () => {
    switch (status) {
      case 'active':
      case 'enforced':
        return 'text-green-500';
      case 'disabled':
        return 'text-muted-foreground';
      case 'error':
        return 'text-red-500';
      default:
        return 'text-muted-foreground';
    }
  };

  const getStatusBadge = () => {
    switch (status) {
      case 'active':
      case 'enforced':
        return <Badge className="bg-green-500">Active</Badge>;
      case 'disabled':
        return <Badge variant="outline">Disabled</Badge>;
      case 'error':
        return <Badge variant="destructive">Error</Badge>;
      default:
        return <Badge>Unknown</Badge>;
    }
  };

  return (
    <div className="border rounded p-4">
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <Icon className={cn('h-5 w-5', getStatusColor())} />
          <div>
            <div className="font-medium">{title}</div>
            <p className="text-sm text-muted-foreground">{description}</p>
          </div>
        </div>
        {getStatusBadge()}
      </div>
    </div>
  );
}

interface PolicyCardProps {
  policy: SecurityPolicy;
}

function PolicyCard({ policy }: PolicyCardProps) {
  return (
    <div className="border rounded p-4">
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <h4 className="font-medium">{policy.name}</h4>
          <p className="text-sm text-muted-foreground">{policy.description}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {policy.allowed_tools?.slice(0, 3).map(tool => (
              <Badge key={tool} variant="outline" className="text-xs">
                {tool}
              </Badge>
            ))}
            {policy.allowed_tools?.length > 3 && (
              <Badge variant="outline" className="text-xs">
                +{policy.allowed_tools.length - 3} more
              </Badge>
            )}
          </div>
        </div>
        <Badge variant={policy.enabled ? 'default' : 'outline'}>
          {policy.enabled ? 'Enabled' : 'Disabled'}
        </Badge>
      </div>
    </div>
  );
}

interface AuditRowProps {
  log: AuditLog;
}

function AuditRow({ log }: AuditRowProps) {
  const getSeverityColor = () => {
    switch (log.severity) {
      case 'high':
      case 'critical':
        return 'text-red-500';
      case 'medium':
        return 'text-yellow-500';
      case 'low':
        return 'text-green-500';
      default:
        return 'text-muted-foreground';
    }
  };

  const getResultColor = () => {
    switch (log.result) {
      case 'allowed':
        return 'text-green-500';
      case 'blocked':
        return 'text-red-500';
      case 'warning':
        return 'text-yellow-500';
      default:
        return 'text-muted-foreground';
    }
  };

  return (
    <tr className="border-b hover:bg-muted/50">
      <td className="p-2 text-muted-foreground">
        {new Date(log.timestamp).toLocaleTimeString()}
      </td>
      <td className="p-2">
        <span className="font-medium">{log.action}</span>
      </td>
      <td className="p-2 text-muted-foreground">
        {log.tool_name || log.file_path || 'N/A'}
      </td>
      <td className="p-2">
        <Badge variant="outline" className="text-xs">
          {log.category}
        </Badge>
      </td>
      <td className="p-2">
        <span className={getResultColor()}>{log.result}</span>
      </td>
      <td className="p-2">
        <span className={cn('text-xs font-medium', getSeverityColor())}>
          {log.severity}
        </span>
      </td>
    </tr>
  );
}