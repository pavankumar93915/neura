/**
 * Chat Page - Core interaction interface
 *
 * Purpose: Main chat interface with streaming response support
 * How it connects: API endpoint /api/v1/chat/stream, SSE streaming
 * What breaks if removed: No chat interface
 */

'use client';

import { useState, useRef, useEffect } from 'react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Loader2, Send, User, Bot, Trash2 } from 'lucide-react';
import { useChat } from '@/hooks/use-chat';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  tool_calls?: any[];
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [sessionId, setSessionId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const { sendMessage, isStreaming, cancelStream, error } = useChat();

  // Generate or load session ID
  useEffect(() => {
    const id = localStorage.getItem('chat_session_id') || crypto.randomUUID();
    localStorage.setItem('chat_session_id', id);
    setSessionId(id);
  }, []);

  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim() || isStreaming || !sessionId) return;

    const userMessage: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content: input.trim(),
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMessage]);
    setInput('');

    try {
      const response = await sendMessage(sessionId, input.trim());

      const assistantMessage: Message = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: response.content,
        timestamp: new Date(),
        tool_calls: response.tool_calls,
      };

      setMessages(prev => [...prev, assistantMessage]);
    } catch (err) {
      console.error('Chat error:', err);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleClear = () => {
    setMessages([]);
    localStorage.removeItem('chat_session_id');
    const id = crypto.randomUUID();
    localStorage.setItem('chat_session_id', id);
    setSessionId(id);
  };

  const handleCancel = () => {
    cancelStream();
    setMessages(prev => prev.filter(m => !m.id.includes('cancel')));
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b bg-background">
        <h1 className="text-lg font-semibold">NEURA AI Assistant</h1>
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleClear}
            className="text-muted-foreground hover:text-destructive"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center py-12">
            <Bot className="h-12 w-12 text-primary mb-4" />
            <h2 className="text-xl font-semibold mb-2">Welcome to NEURA</h2>
            <p className="text-muted-foreground max-w-md">
              I am your AI assistant capable of understanding, reasoning, and acting across systems.
              Ask me anything!
            </p>
          </div>
        ) : (
          messages.map((message) => (
            <MessageBubble key={message.id} message={message} />
          ))
        )}
        <div ref={messagesEndRef} />

        {isStreaming && !error && (
          <div className="flex items-center gap-2 text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            <span className="text-sm">NEURA is thinking... (press Ctrl+C to cancel)</span>
          </div>
        )}

        {error && (
          <div className="text-destructive text-sm p-2 bg-destructive/10 rounded">
            {error}
          </div>
        )}
      </div>

      {/* Input */}
      <div className="border-t bg-background p-4">
        <div className="flex items-end gap-2">
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Ask NEURA anything..."
            className="flex-1"
            disabled={isStreaming}
            onKeyDown={(e) => {
              if (e.key === 'Escape') {
                handleCancel();
              }
            }}
          />
          <Button
            onClick={handleSend}
            disabled={isStreaming || !input.trim()}
            size="icon"
          >
            <Send className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}

function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === 'user';

  return (
    <div
      className={cn(
        'flex gap-3',
        isUser ? 'justify-end' : 'justify-start'
      )}
    >
      <div className={cn(
        'rounded-lg px-4 py-2 max-w-[80%]',
        isUser
          ? 'bg-primary text-primary-foreground'
          : 'bg-muted'
      )}>
        <div className="text-sm whitespace-pre-wrap">{message.content}</div>

        {message.tool_calls && message.tool_calls.length > 0 && (
          <div className="mt-2 pt-2 border-t border-border/50">
            <div className="text-xs text-muted-foreground">Tools used:</div>
            <div className="text-xs">
              {message.tool_calls.map(tc => tc.name).join(', ')}
            </div>
          </div>
        )}
      </div>

      <div className={cn(
        'flex h-6 w-6 shrink-0 select-none items-center justify-center rounded-full text-xs font-medium',
        isUser ? 'bg-primary-foreground text-primary' : 'bg-muted text-muted-foreground'
      )}>
        {isUser ? 'U' : 'A'}
      </div>
    </div>
  );
}