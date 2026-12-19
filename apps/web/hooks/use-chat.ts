/**
 * Chat Hook - Manage chat state and SSE streaming
 *
 * Purpose: Handle chat messages, streaming responses, and cancellation
 * How it connects: API endpoint /api/v1/chat/stream
 * What breaks if removed: No chat state management
 */

import { useState, useCallback } from 'react';

interface ChatResponse {
  content: string;
  tool_calls?: any[];
  done: boolean;
}

export function useChat() {
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [controller, setController] = useState<AbortController | null>(null);

  const sendMessage = useCallback(async (
    sessionId: string,
    message: string
  ): Promise<ChatResponse> => {
    setIsStreaming(true);
    setError(null);

    const abortController = new AbortController();
    setController(abortController);

    try {
      const response = await fetch('/api/v1/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          session_id: sessionId,
          message: message,
        }),
        signal: abortController.signal,
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();

      let fullContent = '';
      let toolCalls: any[] = [];

      if (!reader) {
        throw new Error('No reader available');
      }

      while (true) {
        const { done, value } = await reader.read();

        if (done) {
          setIsStreaming(false);
          break;
        }

        const chunk = decoder.decode(value, { stream: true });

        // Parse SSE format: data: {...}
        const lines = chunk.split('\n');
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              if (data.candidates?.[0]?.content?.parts?.[0]?.text) {
                fullContent += data.candidates[0].content.parts[0].text;
              }
              if (data.tool_calls) {
                toolCalls.push(...data.tool_calls);
              }
            } catch (e) {
              // Parse error, ignore
            }
          }
        }
      }

      return {
        content: fullContent,
        tool_calls: toolCalls.length > 0 ? toolCalls : undefined,
        done: true,
      };
    } catch (err: any) {
      if (err.name !== 'AbortError') {
        setError(err.message || 'Failed to send message');
      }
      setIsStreaming(false);
      throw err;
    } finally {
      setIsStreaming(false);
      setController(null);
    }
  }, []);

  const cancelStream = useCallback(() => {
    if (controller) {
      controller.abort();
      setIsStreaming(false);
      setController(null);
    }
  }, [controller]);

  return {
    isStreaming,
    error,
    sendMessage,
    cancelStream,
  };
}