/**
 * Knowledge Page - RAG pipeline and embeddings management
 *
 * Purpose: Manage knowledge base, embeddings, and vector search indexes
 * How it connects: API endpoint /api/v1/knowledge, /api/v1/collections
 * What breaks if removed: No RAG management interface
 */

'use client';

import { useState } from 'react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import {
  Database,
  Search,
  Brain,
  TrendingUp,
  RefreshCw,
  BarChart3,
  Upload,
  Settings,
  Trash2,
  Copy,
  ExternalLink,
  CheckCircle,
  AlertCircle,
  Clock,
  Layers
} from 'lucide-react';
import { useKnowledge } from '@/hooks/use-knowledge';
import { Collection } from '@/types/knowledge';

export default function KnowledgePage() {
  const [collections, setCollections] = useState<Collection[]>([]);
  const [showCreateCollection, setShowCreateCollection] = useState(false);
  const [collectionName, setCollectionName] = useState('');

  const { isLoading, error, createCollection, refreshCollections, collections: apiCollections } = useKnowledge();

  // Load collections from API or use empty array
  const displayCollections = collections.length > 0 ? collections : (apiCollections || []);

  const handleCreateCollection = async () => {
    if (!collectionName.trim()) return;

    try {
      const newCollection = await createCollection({
        name: collectionName,
        description: `Knowledge base for ${collectionName}`,
        embedding_model: 'text-embedding-004', // Google's embedding model
        vector_size: 768,
      });
      setCollections(prev => [...prev, newCollection]);
      setCollectionName('');
      setShowCreateCollection(false);
    } catch (err) {
      console.error('Failed to create collection:', err);
    }
  };

  const handleRefresh = () => {
    refreshCollections();
    setCollections(apiCollections || []);
  };

  // Fallback stats calculation
  const getTotalDocuments = displayCollections.reduce((sum, c) => sum + (c.document_count || 0), 0);
  const getTotalVectors = displayCollections.reduce((sum, c) => sum + (c.vector_count || 0), 0);

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Knowledge Base</h1>
          <p className="text-muted-foreground">
            Manage RAG collections and vector search indexes
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setShowCreateCollection(true)}
          >
            <Layers className="h-4 w-4 mr-2" />
            New Collection
          </Button>
        </div>
      </div>

      {/* Stats Overview */}
      <div className="grid gap-4 md:grid-cols-4">
        <StatsCard
          title="Collections"
          value={displayCollections.length}
          icon={Database}
        />
        <StatsCard
          title="Total Documents"
          value={getTotalDocuments}
          icon={FileText}
        />
        <StatsCard
          title="Vector Dimension"
          value="768"
          icon={Brain}
        />
        <StatsCard
          title="Embedding Model"
          value="Gemini Embedding"
          icon={TrendingUp}
        />
      </div>

      {/* Knowledge Pipeline Status */}
      <Card>
        <CardHeader>
          <CardTitle>Knowledge Pipeline</CardTitle>
          <CardDescription>
            Status of embeddings, indexing, and queries
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3">
            <KnowledgeStep
              title="Document Processing"
              status="completed"
              progress={100}
              description="Text extraction and chunking"
            />
            <KnowledgeStep
              title="Embedding Generation"
              status="completed"
              progress={100}
              description="Vector representations computed"
            />
            <KnowledgeStep
              title="Vector Storage"
              status="completed"
              progress={100}
              description="Indexed in pgvector collection"
            />
          </div>
        </CardContent>
      </Card>

      {/* Collections */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Collections</h2>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleRefresh}
          >
            <RefreshCw className="h-4 w-4 mr-2" />
            Refresh
          </Button>
        </div>

        {isLoading ? (
          <div className="flex justify-center py-8">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          </div>
        ) : error ? (
          <Card className="border-destructive">
            <CardContent className="pt-6">
              <div className="text-center text-destructive">
                <AlertCircle className="h-12 w-12 mx-auto mb-4" />
                <p className="font-medium">Failed to load knowledge</p>
                <p className="text-sm">{error}</p>
              </div>
            </CardContent>
          </Card>
        ) : displayCollections.length === 0 ? (
          <div className="space-y-4">
            <Card>
              <CardContent className="pt-6">
                <div className="text-center py-8">
                  <Database className="h-12 w-12 text-muted-foreground mb-4" />
                  <h3 className="text-lg font-semibold mb-2">No collections yet</h3>
                  <p className="text-muted-foreground mb-4">
                    Create your first knowledge collection to enable RAG
                  </p>
                  <Button onClick={() => setShowCreateCollection(true)}>
                    <Layers className="h-4 w-4 mr-2" />
                    Create Collection
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>How RAG Works</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  <div className="flex items-start gap-4">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 text-primary font-semibold">
                      1
                    </div>
                    <div>
                      <p className="font-medium">Upload Documents</p>
                      <p className="text-sm text-muted-foreground">
                        Import PDFs, text files, or web pages into collections
                      </p>
                    </div>
                  </div>
                  <div className="flex items-start gap-4">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 text-primary font-semibold">
                      2
                    </div>
                    <div>
                      <p className="font-medium">Generate Embeddings</p>
                      <p className="text-sm text-muted-foreground">
                        Convert text chunks to semantic vectors using Gemini embeddings
                      </p>
                    </div>
                  </div>
                  <div className="flex items-start gap-4">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 text-primary font-semibold">
                      3
                    </div>
                    <div>
                      <p className="font-medium">Vector Search</p>
                      <p className="text-sm text-muted-foreground">
                        Find relevant documents via cosine similarity in pgvector
                      </p>
                    </div>
                  </div>
                  <div className="flex items-start gap-4">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 text-primary font-semibold">
                      4
                    </div>
                    <div>
                      <p className="font-medium">Augment Responses</p>
                      <p className="text-sm text-muted-foreground">
                        Include retrieved docs in prompts for grounded responses
                      </p>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {displayCollections.map(collection => (
              <CollectionCard
                key={collection.id}
                collection={collection}
                onDelete={() => {/* Handle delete */}}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function StatsCard({
  title,
  value,
  icon: Icon
}: {
  title: string;
  value: number | string;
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
      </CardContent>
    </Card>
  );
}

interface KnowledgeStepProps {
  title: string;
  status: 'pending' | 'processing' | 'completed' | 'error';
  progress: number;
  description: string;
}

function KnowledgeStep({ title, status, progress, description }: KnowledgeStepProps) {
  const getStatusIcon = () => {
    switch (status) {
      case 'completed': return CheckCircle;
      case 'processing': return Clock;
      case 'error': return AlertCircle;
      default: return Clock;
    }
  };

  const getStatusColor = () => {
    switch (status) {
      case 'completed': return 'text-green-500';
      case 'processing': return 'text-yellow-500';
      case 'error': return 'text-red-500';
      default: return 'text-muted-foreground';
    }
  };

  const Icon = getStatusIcon();

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Icon className={cn('h-5 w-5', getStatusColor())} />
          <span className="font-medium">{title}</span>
        </div>
        <Badge variant={status === 'completed' ? 'default' : 'outline'}>
          {status}
        </Badge>
      </div>
      <p className="text-sm text-muted-foreground">{description}</p>
      {status === 'processing' && (
        <Progress value={progress} className="h-2" />
      )}
    </div>
  );
}

interface CollectionCardProps {
  collection: Collection;
  onDelete: () => void;
}

function CollectionCard({ collection, onDelete }: CollectionCardProps) {
  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between">
          <CardTitle className="text-base">{collection.name}</CardTitle>
          <Badge>{collection.document_count || 0} docs</Badge>
        </div>
        <CardDescription className="mt-1">
          {collection.description}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-4 text-xs">
            <div>
              <span className="text-muted-foreground">Embedding Model</span>
              <p className="font-medium">{collection.embedding_model || 'N/A'}</p>
            </div>
            <div>
              <span className="text-muted-foreground">Vector Count</span>
              <p className="font-medium">{collection.vector_count || 0}</p>
            </div>
          </div>

          <div className="flex gap-2">
            <Button size="sm" variant="ghost" className="flex-1">
              <Search className="h-4 w-4 mr-1" />
              Query
            </Button>
            <Button size="sm" variant="ghost" className="flex-1">
              <Settings className="h-4 w-4 mr-1" />
              Settings
            </Button>
            <Button
              size="sm"
              variant="ghost"
              className="text-destructive"
              onClick={onDelete}
            >
              <Trash2 className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}