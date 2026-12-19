/**
 * Progress Component - Reusable progress bar
 *
 * Purpose: Consistent progress indicator styling
 * How it connects: All loading and upload states
 * What breaks if removed: Broken progress indicators
 */

import * as React from 'react';
import { cn } from '@/lib/utils';

const Progress = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement> & { value?: number }
>(({ className, value = 0, ...props }, ref) => (
  <div
    ref={ref}
    className={cn(
      'relative w-full overflow-hidden rounded-full bg-muted',
      className
    )}
    {...props}
  >
    <div
      className="h-full w-full bg-primary transition-all duration-500"
      style={{ width: `${value}%` }}
    />
  </div>
))
Progress.displayName = 'Progress'

export { Progress }