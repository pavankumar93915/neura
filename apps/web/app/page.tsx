/**
 * Dashboard Page - Main overview page
 *
 * Purpose: Provide quick access to all NEURA features
 * How it connects: All features via direct links
 * What breaks if removed: No dashboard overview
 */

'use client';

import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import {
  MessageSquare,
  Users,
  Database,
  Shield,
  Activity,
  TrendingUp,
  Clock,
  CheckCircle
} from 'lucide-react';
import Link from 'next/link';

export default function DashboardPage() {
  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold">Dashboard</h1>
        <p className="text-muted-foreground mt-2">
          Welcome to NEURA AI Agent Platform
        </p>
      </div>

      {/* Quick Stats */}
      <div className="grid gap-4 md:grid-cols-4">
        <StatCard
          title="Active Agents"
          value="3"
          change="+2 this week"
          icon={Users}
        />
        <StatCard
          title="Messages Today"
          value="127"
          change="+15%"
          icon={MessageSquare}
        />
        <StatCard
          title="Files Indexed"
          value="42"
          change="All indexed"
          icon={Database}
        />
        <StatCard
          title="Security Events"
          value="8"
          change="-2 blocked"
          icon={Shield}
        />
      </div>

      {/* Quick Actions */}
      <Card>
        <CardHeader>
          <CardTitle>Quick Actions</CardTitle>
          <CardDescription>
            Start working with NEURA
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3">
            <QuickActionCard
              title="Start Chatting"
              description="Ask questions and get streaming responses"
              icon={MessageSquare}
              href="/chat"
              primary
            />
            <QuickActionCard
              title="Manage Agents"
              description="Create and control AI agents"
              icon={Users}
              href="/agents"
            />
            <QuickActionCard
              title="Upload Files"
              description="Add documents for RAG"
              icon={Database}
              href="/knowledge"
            />
          </div>
        </CardContent>
      </Card>

      {/* System Status */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <SystemStatusCard
          title="AI Model"
          status="healthy"
          details="Gemini 2.5 Flash active"
        />
        <SystemStatusCard
          title="Vector DB"
          status="healthy"
          details="pgvector initialized"
        />
        <SystemStatusCard
          title="Security"
          status="healthy"
          details="All policies enforced"
        />
      </div>

      {/* Recent Activity */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Activity</CardTitle>
          <CardDescription>
            Latest events from your agents
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <ActivityItem
              action="Chat with Assistant"
              time="2 minutes ago"
              status="completed"
            />
            <ActivityItem
              action="Query Knowledge Collection"
              time="5 minutes ago"
              status="completed"
            />
            <ActivityItem
              action="Agent: ResearchBot started"
              time="10 minutes ago"
              status="running"
            />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function StatCard({
  title,
  value,
  change,
  icon: Icon
}: {
  title: string;
  value: string | number;
  change?: string;
  icon: React.ElementType;
}) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="text-sm font-medium">{title}</CardTitle>
        <Icon className="h-4 w-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value}</div>
        {change && (
          <p className="text-xs text-muted-foreground">{change}</p>
        )}
      </CardContent>
    </Card>
  );
}

interface QuickActionCardProps {
  title: string;
  description: string;
  icon: React.ElementType;
  href: string;
  primary?: boolean;
}

function QuickActionCard({ title, description, icon: Icon, href, primary }: QuickActionCardProps) {
  return (
    <Link href={href}>
      <Card className={cn('hover:shadow-md transition-shadow cursor-pointer', primary && 'border-primary')}>
        <CardContent className="pt-6">
          <div className="flex items-start gap-4">
            <div className={cn('p-3 rounded-full', primary ? 'bg-primary/10' : 'bg-muted')}>
              <Icon className={cn('h-6 w-6', primary ? 'text-primary' : 'text-muted-foreground')} />
            </div>
            <div>
              <h3 className="font-medium">{title}</h3>
              <p className="text-sm text-muted-foreground">{description}</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </Link>
  );
}

interface SystemStatusCardProps {
  title: string;
  status: 'healthy' | 'warning' | 'error';
  details: string;
}

function SystemStatusCard({ title, status, details }: SystemStatusCardProps) {
  const getStatusIcon = () => {
    switch (status) {
      case 'healthy': return CheckCircle;
      case 'warning': return Clock;
      case 'error': return Shield;
    }
  };

  const getStatusColor = () => {
    switch (status) {
      case 'healthy': return 'text-green-500';
      case 'warning': return 'text-yellow-500';
      case 'error': return 'text-red-500';
    }
  };

  const StatusIcon = getStatusIcon();

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm flex items-center gap-2">
          <StatusIcon className={cn('h-4 w-4', getStatusColor())} />
          {title}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-muted-foreground">{details}</p>
      </CardContent>
    </Card>
  );
}

interface ActivityItemProps {
  action: string;
  time: string;
  status: 'completed' | 'running' | 'failed';
}

function ActivityItem({ action, time, status }: ActivityItemProps) {
  const getStatusBadge = () => {
    switch (status) {
      case 'completed':
        return <Badge className="bg-green-500">Done</Badge>;
      case 'running':
        return <Badge className="bg-blue-500">Running</Badge>;
      case 'failed':
        return <Badge className="bg-red-500">Failed</Badge>;
    }
  };

  return (
    <div className="flex items-center justify-between p-3 border rounded-lg">
      <div>
        <p className="font-medium text-sm">{action}</p>
        <p className="text-xs text-muted-foreground">{time}</p>
      </div>
      {getStatusBadge()}
    </div>
  );
}