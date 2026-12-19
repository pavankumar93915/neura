/**
 * Root Layout - Main layout wrapper for NEURA AI Agent Platform
 *
 * Purpose: Provides the root layout with providers (Theme, Socket, Query, etc.)
 * How it connects: Wraps all pages with global state and styling
 * What breaks if removed: No global styling, no providers for clients
 */

import './globals.css';
import { Inter } from 'next/font/google';
import { Toaster } from 'sonner';
import { ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from 'react-query';
import { Sidebar } from '@/components/sidebar';
import { cn } from '@/lib/utils';

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
});

export const metadata = {
  title: 'NEURA AI Agent Platform',
  description: 'Self-learning AI agents with RAG, security, and orchestration',
  keywords: 'AI agents, RAG, security, productivity',
};

const queryClient = new QueryClient();

export default function RootLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <html lang="en">
      <head />
      <body className={cn(inter.variable, 'min-h-screen bg-background text-foreground font-inter')}>
        <QueryClientProvider client={queryClient}>
          <div className="flex h-screen">
            <Sidebar />
            <main className="flex-1 overflow-y-auto">
              {children}
            </main>
          </div>
          <Toaster position="bottom-right" />
        </QueryClientProvider>
      </body>
    </html>
  );
}