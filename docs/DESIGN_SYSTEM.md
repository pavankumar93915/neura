# NEURA Design System

## 1. Design Philosophy
- **Clean, Airy, Modern**: Generous whitespace, soft gradients, and balanced hierarchy.
- **Light Theme with Dark Option**: Near-white background (`#f8fafc` / `#090d16`) with high-contrast text conforming to WCAG AA.
- **Large Rounded Cards**: Border radii from 16px to 24px (`rounded-2xl` and `rounded-3xl`) with subtle hairline borders (`border-border/60`).
- **Calm Accent Palette**: Sophisticated Indigo-to-Blue tones (`hsl(221, 83%, 53%)`) conveying intelligence and trust.
- **Motion & Feedback**: Smooth micro-interactions, skeleton loaders, and graceful transitions respecting `prefers-reduced-motion`.

---

## 2. Color Palette & Tokens

### Light Theme
- **Background**: `#f8fafc` (Slate 50)
- **Surface / Card**: `#ffffff` (Pure White)
- **Border**: `#e2e8f0` (Slate 200)
- **Text Primary**: `#0f172a` (Slate 900)
- **Text Secondary**: `#64748b` (Slate 500)
- **Accent Primary**: `#3b82f6` / `#2563eb` (Blue 500 / 600)
- **Accent Indigo**: `#6366f1` (Indigo 500)
- **Success**: `#10b981` (Emerald 500)
- **Destructive**: `#ef4444` (Red 500)

### Dark Theme
- **Background**: `#090d16` (Deep Obsidian)
- **Surface / Card**: `#111827` (Gray 900)
- **Border**: `#1f2937` (Gray 800)
- **Text Primary**: `#f9fafb` (Gray 50)
- **Text Secondary**: `#9ca3af` (Gray 400)
- **Accent Primary**: `#60a5fa` (Blue 400)

---

## 3. Typography
- **Font Family**: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif
- **Heading 1**: 24px - 32px (`text-2xl` - `text-3xl`), semi-bold / bold
- **Heading 2**: 18px - 20px (`text-lg` - `text-xl`), semi-bold
- **Body**: 14px - 16px (`text-sm` - `text-base`), regular
- **Mono**: JetBrains Mono, Fira Code, monospace for tokens, telemetry, and code blocks

---

## 4. Component Kit & Patterns
- **Buttons**: Pill-like or slightly rounded with subtle hover lift and active press scale.
- **Cards**: Border-bordered cards with soft shadows (`shadow-sm` on rest, `shadow-md` on hover).
- **Badges**: Rounded pill status indicators with soft pastel backgrounds.
- **Sidebar**: Clean collapsible navigation rail with prominent branding.
- **Empty States**: Friendly illustration or icon with actionable primary button.
- **Skeleton Loaders**: Pulsing placeholders matching exact card shapes.
