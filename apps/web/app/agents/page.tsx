/**
 * Agents Page - Agent management and monitoring
 *
 * Purpose: List, create, and control AI agents
 * How it connects: API endpoint /api/v1/agents, WebSocket for real-time status
 * What breaks if removed: No agent management interface
 */

'use client';

import { useState, useEffect } from 'react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Progress } from '@/components/ui/progress';
import {
  Users,
  Play,
  Pause,
  StopCircle,
  Settings,
  Activity,
  CheckCircle,
  XCircle,
  AlertCircle,
  PlusCircle,
  BarChart3
} from 'lucide-react';
import { useAgents } from '@/hooks/use-agents';
import { Agent } from '@/types/agent';

export default function AgentsPage() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [showCreateModal, setShowCreateModal] = useState(false);

  const { agents: apiAgents, isLoading, error, createAgent, controlAgent } = useAgents();

  useEffect(() => {
    setAgents(apiAgents || []);
  }, [apiAgents]);

  const handleCreateAgent = async () => {
    setIsCreating(true);
    try {
      const newAgent = await createAgent({
        name: `Agent-${Date.now()}`,
        description: 'New AI agent instance',
        capabilities: ['reasoning', 'tool_use'],
        max_tokens: 4096,
        temperature: 0.7,
      });
      setAgents(prev => [...prev, newAgent]);
      setShowCreateModal(false);
    } catch (err) {
      console.error('Failed to create agent:', err);
    } finally {
      setIsCreating(false);
    }
  };

  const handleControlAgent = async (agentId: string, action: 'start' | 'pause' | 'stop') => {
    try {
      await controlAgent(agentId, action);
    } catch (err) {
      console.error(`Failed to ${action} agent:`, err);
    }
  };

  if (isLoading) {
    return (
      <div className="p-6">
        <div className="flex items-center justify-center h-64">
          <div className="text-center">
            <Activity className="h-8 w-8 animate-spin mx-auto mb-4 text-primary" />
            <p>Loading agents...</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Agents</h1>
          <p className="text-muted-foreground">
            Manage your AI agents and monitor their performance
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setShowCreateModal(true)}
          >
            <BarChart3 className="h-4 w-4 mr-2" />
            Analytics
          </Button>
          <Button
            size="sm"
            onClick={() => setShowCreateModal(true)}
          >
            <PlusCircle className="h-4 w-4 mr-2" />
            New Agent
          </Button>
        </div>
      </div>

      {/* Stats Overview */}
      <div className="grid gap-4 md:grid-cols-4">
        <StatsCard
          title="Total Agents"
          value={agents.length}
          icon={Users}
          trend="+12%"
        />
        <StatsCard
          title="Active"
          value={agents.filter(a => a.status === 'running').length}
          icon={Play}
          trend="+8%"
        />
        <StatsCard
          title="Running Tasks"
          value={agents.reduce((sum, a) => sum + (a.running_tasks || 0), 0)}
          icon={Activity}
        />
        <StatsCard
          title="Errors"
          value={agents.filter(a => a.status === 'error').length}
          icon={AlertCircle}
          trend="-3%"
        />
      </div>

      {/* Error State */}
      {error && (
        <Card className="border-destructive">
          <CardContent className="pt-6">
            <div className="flex items-center gap-3">
              <AlertCircle className="h-5 w-5 text-destructive" />
              <div>
                <p className="font-medium">Failed to load agents</p>
                <p className="text-sm text-muted-foreground">{error}</p>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Agents List */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {agents.length === 0 ? (
          <div className="col-span-full flex flex-col items-center justify-center py-12 text-center">
            <Users className="h-12 w-12 text-muted-foreground mb-4" />
            <h3 className="text-lg font-semibold mb-2">No agents yet</h3>
            <p className="text-muted-foreground mb-4">
              Create your first agent to get started
            </p>
            <Button onClick={() => setShowCreateModal(true)}>
              <PlusCircle className="h-4 w-4 mr-2" />
              Create Agent
            </Button>
          </div>
        ) : (
          agents.map(agent => (
            <AgentCard
              key={agent.id}
              agent={agent}
              isSelected={selectedAgent === agent.id}
              onSelect={() => setSelectedAgent(agent.id)}
              onControl={handleControlAgent}
            />
          ))
        )}
      </div>

      {/* Create Modal */}
      {showCreateModal && (
        <CreateAgentModal
          isOpen={showCreateModal}
          onClose={() => setShowCreateModal(false)}
          onCreate={handleCreateAgent}
          isCreating={isCreating}
        />
      )}
    </div>
  );
}

function StatsCard({
  title,
  value,
  icon: Icon,
  trend
}: {
  title: string;
  value: number | string;
  icon: React.ElementType;
  trend?: string;
}) {
  return (
    <Card>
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

function AgentCard({
  agent,
  isSelected,
  onSelect,
  onControl
}: {
  agent: Agent;
  isSelected: boolean;
  onSelect: () => void;
  onControl: (agentId: string, action: 'start' | 'pause' | 'stop') => void;
}) {
  const getStatusIcon = () => {
    switch (agent.status) {
      case 'running': return Play;
      case 'paused': return Pause;
      case 'stopped': return StopCircle;
      case 'error': return XCircle;
      default: return StopCircle;
    }
  };

  const getStatusColor = () => {
    switch (agent.status) {
      case 'running': return 'bg-green-500';
      case 'paused': return 'bg-yellow-500';
      case 'error': return 'bg-red-500';
      case 'stopped': return 'bg-gray-500';
      default: return 'bg-gray-500';
    }
  };

  const StatusIcon = getStatusIcon();

  return (
    <Card
      className={cn(
        'cursor-pointer transition-all hover:shadow-md',
        isSelected && 'ring-2 ring-primary'
      )}
      onClick={onSelect}
    >
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between">
          <CardTitle className="text-base">{agent.name}</CardTitle>
          <Badge
            className={cn(getStatusColor(), 'text-white')}
            variant="secondary"
          >
            <StatusIcon className="h-3 w-3 mr-1" />
            {agent.status}
          </Badge>
        </div>
        <CardDescription className="mt-1">
          {agent.description}
        </CardDescription>
      </CardHeader>
      <CardContent className="pb-4">
        {/* Resource Usage */}
        {agent.cpu_usage && (
          <div className="space-y-2">
            <div className="flex justify-between text-xs">
              <span>CPU</span>
              <span>{agent.cpu_usage}%</span>
            </div>
            <Progress value={agent.cpu_usage} className="h-2" />
          </div>
        )}

        {/* Tasks */}
        {agent.running_tasks && agent.running_tasks > 0 && (
          <div className="mt-3 pt-3 border-t">
            <div className="flex justify-between text-xs">
              <span>Running Tasks</span>
              <span>{agent.running_tasks}</span>
            </div>
          </div>
        )}

        {/* Action Buttons */}
        <div className="mt-4 flex gap-2">
          {agent.status === 'running' ? (
            <Button
              size="sm"
              variant="outline"
              onClick={(e) => {
                e.stopPropagation();
                onControl(agent.id, 'pause');
              }}
            >
              <Pause className="h-4 w-4 mr-1" />
              Pause
            </Button>
          ) : (
            <Button
              size="sm"
              onClick={(e) => {
                e.stopPropagation();
                onControl(agent.id, 'start');
              }}
            >
              <Play className="h-4 w-4 mr-1" />
              Start
            </Button>
          )}
          <Button
            size="sm"
            variant="ghost"
            onClick={(e) => {
              e.stopPropagation();
              // Open settings modal
            }}
          >
            <Settings className="h-4 w-4" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function CreateAgentModal({
  isOpen,
  onClose,
  onCreate,
  isCreating
}: {
  isOpen: boolean;
  onClose: () => void;
  onCreate: () => Promise<void>;
  isCreating: boolean;
}) {
  const [name, setName] = useState('');

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-sm flex items-center justify-center">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>Create New Agent</CardTitle>
          <CardDescription>
            Configure a new AI agent instance
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <label className="text-sm font-medium mb-2 block">Name</label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Agent name"
              disabled={isCreating}
            />
          </div>
          <div>
            <label className="text-sm font-medium mb-2 block">Description</label>
            <Input
              placeholder="What should this agent do?"
              disabled={isCreating}
            />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}