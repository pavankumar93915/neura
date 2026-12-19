/**
 * Files Hook - Manage file uploads and file state
 *
 * Purpose: Handle file upload, search, and management
 * How it connects: API endpoint /api/v1/files
 * What breaks if removed: No file state management
 */

import { useState, useCallback } from 'react';
import { FileType } from '@/types/file';

export function useFiles() {
  const [files, setFiles] = useState<FileType[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const uploadFile = useCallback(async (
    file: File,
    onProgress?: (progress: number) => void
  ): Promise<FileType> => {
    setError(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch('/api/v1/files/upload', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      const uploadedFile: FileType = {
        id: data.id,
        name: data.name,
        type: data.type,
        size: data.size,
        status: 'indexed',
        created_at: new Date(data.created_at),
        path: data.path,
      };

      setFiles(prev => [...prev, uploadedFile]);
      return uploadedFile;
    } catch (err: any) {
      setError(err.message || 'Failed to upload file');
      throw err;
    }
  }, []);

  const deleteFile = useCallback(async (fileId: string): Promise<void> => {
    setError(null);

    try {
      const response = await fetch(`/api/v1/files/${fileId}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      setFiles(prev => prev.filter(file => file.id !== fileId));
    } catch (err: any) {
      setError(err.message || 'Failed to delete file');
      throw err;
    }
  }, []);

  const searchFiles = useCallback(async (query: string): Promise<FileType[]> => {
    setError(null);

    try {
      const response = await fetch(`/api/v1/files/search?q=${encodeURIComponent(query)}`);

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      const results: FileType[] = data.results.map((item: any) => ({
        id: item.id,
        name: item.name,
        type: item.type,
        size: item.size,
        status: item.status,
        created_at: new Date(item.created_at),
        path: item.path,
      }));

      setFiles(results);
      return results;
    } catch (err: any) {
      setError(err.message || 'Failed to search files');
      throw err;
    }
  }, []);

  const fetchFiles = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await fetch('/api/v1/files');
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data = await response.json();

      const fileList: FileType[] = data.files.map((item: any) => ({
        id: item.id,
        name: item.name,
        type: item.type,
        size: item.size,
        status: item.status || 'indexed',
        created_at: new Date(item.created_at),
        path: item.path,
      }));

      setFiles(fileList);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch files');
    } finally {
      setIsLoading(false);
    }
  }, []);

  return {
    files,
    isLoading,
    error,
    uploadFile,
    deleteFile,
    searchFiles,
    fetchFiles,
  };
}