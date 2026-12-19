/**
 * Sidebar Component - Navigation for NEURA web app
 *
 * Purpose: Provide consistent navigation across all pages
 * How it connects: All layout and page components
 * What breaks if removed: No navigation interface
 */

'use client';

import { usePathname } from 'next/navigation';
import Link from 'next/link';
import { cn } from '@/lib/utils';
import {
  Home,
  MessageSquare,
  Users,
  FileText,
  Database,
  Shield,
  Settings,
  BarChart3,
  LogOut
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';

const navigation = [
  { name: 'Overview', href: '/', icon: Home },
  { name: 'Chat', href: '/chat', icon: MessageSquare },
  { name: 'Agents', href: '/agents', icon: Users },
  { name: 'Files', href: '/files', icon: FileText },
  { name: 'Knowledge', href: '/knowledge', icon: Database },
  { name: 'Security', href: '/security', icon: Shield },
  { name: 'Performance', href: '/performance', icon: BarChart3 },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <div className="flex h-screen w-full bg-background border-r p-4">
      <div className="flex flex-col">
        {/* Logo */}
        <div className="flex items-center gap-2 mb-8">
          <div className="h-8 w-8 rounded-lg bg-primary flex items-center justify-center">
            <Brain className="h-5 w-5 text-primary-foreground" />
          </div>
          <span className="font-bold text-xl">NEURA</span>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1">
          {navigation.map((item) => {
            const Icon = item.icon;
            const isActive = pathname === item.href;

            return (
              <Link
                key={item.name}
                href={item.href}
                className={cn(
                  'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-accent text-accent-foreground'
                    : 'text-muted-foreground hover:bg-accent/50 hover:text-accent-foreground'
                )}
              >
                <Icon className="h-5 w-5" />
                {item.name}
              </Link>
            );
          })}
        </nav>

        {/* Footer */}
        <div className="mt-auto">
          <div className="border-t pt-4">
            <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-accent/50 hover:text-accent-foreground">
              <Settings className="h-5 w-5" />
              Settings
            </button>
            <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-accent/50 hover:text-accent-foreground">
              <LogOut className="h-5 w-5" />
              Logout
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function Brain() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="h-5 w-5"
    >
      <path d="M12 2a2 2 0 0 1 2 2v3.17l1.89 1.89a2 2 0 0 1-2.83 2.83L12 7.25V18a2 2 0 0 1-2-2V8.75L8.11 6.17a2 2 0 0 1 2.83-2.83L12 2z" />
    </svg>
  );
}