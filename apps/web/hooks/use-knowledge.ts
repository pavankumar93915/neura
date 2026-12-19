/**
 * Knowledge Hook - Manage knowledge collections and embeddings
 *
 * Purpose: Handle RAG collection management and embedding config
 * How it connects: API endpoint /api/v1/knowledge
 * What breaks if removed: No knowledge state management
 */

import { useState, useCallback } from 'react';
import { Collection } from '@/types/knowledge';

export function useKnowledge() {
  const [collections, setCollectionsState] = useState<Collection[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchCollections = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await fetch('/api/v1/knowledge/collections');
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data = await response.json();
      setCollectionsState(data.collections || []);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch collections');
    } finally {
      setIsLoading(false);
    }
  }, []);

  const createCollection = useCallback(async (collectionData: Partial<Collection>): Promise<Collection> => {
    setError(null);

    try {
      const response = await fetch('/api/v1/knowledge/collections', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(collectionData),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      const newCollection: Collection = {
        id: data.id,
        name: data.name,
        description: data.description,
        embedding_model: data.embedding_model,
        vector_size: data.vector_size,
        document_count: 0,
        vector_count: 0,
        created_at: new Date(data.created_at),
        status: 'active',
      };

      setCollectionsState(prev => [...prev, newCollection]);
      return newCollection;
    } catch (err: any) {
      setError(err.message || 'Failed to create collection');
      throw err;
    }
  }, []);

  const deleteCollection = useCallback(async (collectionId: string): Promise<void> => {
    setError(null);

    try {
      const response = await fetch(`/api/v1/knowledge/collections/${collectionId}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      setCollectionsState(prev => prev.filter(c => c.id !== collectionId));
    } catch (err: any) {
      setError(err.message || 'Failed to delete collection');
      throw err;
    }
  }, []);

  const indexDocuments = useCallback(async (collectionId: string): Promise<void> => {
    setError(null);

    try {
      const response = await fetch(`/api/v1/knowledge/collections/${collectionId}/index`, {
        method: 'POST',
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
    } catch (err: any) {
      setError(err.message || 'Failed to index documents');
      throw err;
    }
  }, []);

  const refreshCollections = useCallback(() => {
    fetchCollections();
  }, [fetchCollections]);

  return {
    collections,
    isLoading,
    error,
    fetchCollections,
    createCollection,
    deleteCollection,
    indexDocuments,
    refreshCollections,
  };
}