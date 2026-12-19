/**
 * Files Page - Document management and upload
 *
 * Purpose: Upload, organize, and query files
 * How it connects: API endpoint /api/v1/files, /api/v1/knowledge
 * What breaks if removed: No file management
 */

'use client';

import { useState } from 'react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import {
  FileText,
  Folder,
  Upload,
  Search,
  FileDown,
  FileUp,
  Trash2,
  Copy,
  ExternalLink,
  CheckCircle,
  XCircle,
  Database,
  Image as ImageIcon,
  FileAudio,
  FileVideo
} from 'lucide-react';
import { useFiles } from '@/hooks/use-files';
import { FileType } from '@/types/file';

export default function FilesPage() {
  const [uploadProgress, setUploadProgress] = useState<Record<string, number>>({});
  const [showUploadDialog, setShowUploadDialog] = useState(false);

  const { files, isLoading, error, uploadFile, deleteFile, searchFiles } = useFiles();
  const [searchQuery, setSearchQuery] = useState('');

  const handleFileUpload = async (files: FileList) => {
    for (const file of files) {
      const fileId = crypto.randomUUID();
      setUploadProgress(prev => ({ ...prev, [fileId]: 0 }));

      try {
        await uploadFile(file, (progress) => {
          setUploadProgress(prev => ({ ...prev, [fileId]: progress }));
        });
        setUploadProgress(prev => {
          const newProgress = { ...prev };
          delete newProgress[fileId];
          return newProgress;
        });
      } catch (err) {
        console.error('Upload failed:', err);
      }
    }
  };

  const handleSearch = (query: string) => {
    setSearchQuery(query);
    if (query) {
      searchFiles(query);
    }
  };

  const getFileIcon = (type: FileType) => {
    switch (type) {
      case 'image': return ImageIcon;
      case 'audio': return FileAudio;
      case 'video': return FileVideo;
      case 'pdf': return FileText;
      case 'text': return FileText;
      case 'code': return FileText;
      default: return FileText;
    }
  };

  const formatSize = (size: number) => {
    if (size < 1024) return `${size} B`;
    if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
    return `${(size / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Files & Knowledge</h1>
          <p className="text-muted-foreground">
            Upload and manage documents for RAG and agent knowledge
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setShowUploadDialog(true)}
          >
            <Database className="h-4 w-4 mr-2" />
            Import Knowledge Base
          </Button>
          <Button
            size="sm"
            onClick={() => setShowUploadDialog(true)}
          >
            <Upload className="h-4 w-4 mr-2" />
            Upload Files
          </Button>
        </div>
      </div>

      {/* Stats Overview */}
      <div className="grid gap-4 md:grid-cols-4">
        <StatsCard
          title="Total Files"
          value={files?.length || 0}
          icon={FileText}
        />
        <StatsCard
          title="Indexed"
          value={files?.filter(f => f.status === 'indexed').length || 0}
          icon={CheckCircle}
        />
        <StatsCard
          title="Images"
          value={files?.filter(f => f.type === 'image').length || 0}
          icon={ImageIcon}
        />
        <StatsCard
          title="Storage Used"
          value={formatSize(files?.reduce((sum, f) => sum + (f.size || 0), 0) || 0)}
          icon={Folder}
        />
      </div>

      {/* Search & Filters */}
      <div className="flex items-center gap-4">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search files..."
            value={searchQuery}
            onChange={(e) => handleSearch(e.target.value)}
            className="pl-10"
          />
        </div>

        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm">
            <FileDown className="h-4 w-4 mr-2" />
            Export
          </Button>
        </div>
      </div>

      {/* Files Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {isLoading ? (
          <div className="col-span-full flex justify-center py-8">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          </div>
        ) : error ? (
          <Card className="col-span-full">
            <CardContent className="pt-6">
              <div className="text-center text-destructive">
                <XCircle className="h-12 w-12 mx-auto mb-4" />
                <p className="font-medium">Failed to load files</p>
                <p className="text-sm">{error}</p>
              </div>
            </CardContent>
          </Card>
        ) : (files && files.length > 0) ? (
          files.map((file) => (
            <FileCard
              key={file.id}
              file={file}
              getFileIcon={getFileIcon}
              formatSize={formatSize}
              uploadProgress={uploadProgress[file.id]}
              onUploadProgress={handleFileUpload}
              onDelete={deleteFile}
            />
          ))
        ) : (
          <div className="col-span-full flex flex-col items-center justify-center py-12 text-center">
            <Folder className="h-12 w-12 text-muted-foreground mb-4" />
            <h3 className="text-lg font-semibold mb-2">No files yet</h3>
            <p className="text-muted-foreground mb-4">
              Upload your first file to enable knowledge-based responses
            </p>
            <Button onClick={() => setShowUploadDialog(true)}>
              <Upload className="h-4 w-4 mr-2" />
              Upload Files
            </Button>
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

function FileCard({
  file,
  getFileIcon,
  formatSize,
  uploadProgress,
  onUploadProgress,
  onDelete
}: {
  file: FileType & { id: string; name: string; size?: number; status?: string; type: FileType };
  getFileIcon: (type: FileType) => React.ElementType;
  formatSize: (size: number) => string;
  uploadProgress: Record<string, number>;
  onUploadProgress: (files: FileList) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
}) {
  const Icon = getFileIcon(file.type);
  const [isDeleting, setIsDeleting] = useState(false);

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <Icon className="h-5 w-5 text-muted-foreground" />
            <CardTitle className="text-base truncate max-w-[200px]">
              {file.name}
            </CardTitle>
          </div>
          {file.status === 'uploading' && uploadProgress[file.id] > 0 && (
            <Badge variant="outline">
              {uploadProgress[file.id]}%
            </Badge>
          )}
          {file.status === 'indexed' && (
            <Badge className="bg-green-500">Indexed</Badge>
          )}
        </div>
        <CardDescription className="mt-1">
          {file.size ? formatSize(file.size) : 'Unknown size'}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex items-center justify-between text-xs">
          <div className="text-muted-foreground">
            Type: {file.type}
          </div>
          <div className="text-muted-foreground">
            Status: {file.status}
          </div>
        </div>

        {file.status === 'uploading' && (
          <Progress value={uploadProgress[file.id] || 0} className="mt-2 h-2" />
        )}

        <div className="mt-4 flex gap-2">
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {/* Copy link */}}
          >
            <Copy className="h-4 w-4" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {/* Preview */}}
          >
            <ExternalLink className="h-4 w-4" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="ml-auto"
            onClick={async () => {
              setIsDeleting(true);
              await onDelete(file.id);
            }}
            disabled={isDeleting}
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}