# MockMate Hire 2.0 — Design System

## 1. Visual Direction
MockMate Hire uses a calm, high-contrast, enterprise SaaS visual system designed for recruitment command centers and candidate interview workflows.

- **Primary identity:** Strictly `MockMate Hire`
- **Design references (quality bar):** Linear, Stripe, Vercel, Notion (no copied branding)
- **Surfaces & density:** Clean bordered cards, restrained gradients, generous readable spacing, tabular numerals on KPIs/tables/timers.

---

## 2. Color Tokens
Defined in [tokens.css](file:///c:/Users/sukes/OneDrive/Desktop/IIT%20PATNA/HackN/MockMate%20Hire/Frontend/src/styles/tokens.css) using Tailwind CSS v4 `@theme` variables.

| Token | Light Mode | Dark Mode (`[data-theme="dark"]`) | Usage |
| --- | --- | --- | --- |
| `--color-brand-primary` | `#635BFF` | `#635BFF` | Primary actions, active nav indicator, focus accents |
| `--color-brand-dark` | `#4B43D6` | `#4B43D6` | Primary button hover state |
| `--color-brand-deep` | `#17172B` | `#17172B` | Split-screen auth panel, dark media frames |
| `--color-brand-tint` | `#8B7CFF` | `#8B7CFF` | Subtle highlights, secondary chart bars |
| `--color-bg-base` | `#F8F9FC` | `#0F101A` | Application canvas background |
| `--color-bg-card` | `#FFFFFF` | `#171826` | Cards, sidebar, sticky topbar, modals |
| `--color-bg-subtle` | `#F1F3F8` | `#1F2133` | Subtle fills, hover states, table headers |
| `--color-bg-brand` | `#F0EFFF` | `rgba(99, 91, 255, 0.18)` | Active nav pill, brand icon badges |
| `--color-text-primary` | `#171923` | `#F4F5F8` | Headings, primary data values |
| `--color-text-secondary` | `#374151` | `#D4D8E3` | Body copy, form labels |
| `--color-text-muted` / `--color-text-tertiary` | `#687083` | `#9AA2B8` | Supporting labels, helper copy |
| `--color-text-subtle` | `#9AA2B4` | `#6E7690` | Placeholders, section micro-labels |
| `--color-border-default` | `#E8EAF0` | `#2B2E45` | Card, input, divider borders |
| `--color-border-strong` | `#D0D5E2` | `#3D4160` | Hover border emphasis |
| `--color-success` | `#16A36A` | `#16A36A` | Completed states, active resume badge |
| `--color-warning` | `#E5A12B` | `#E5A12B` | Pending states, timer warning |
| `--color-danger` / `--color-error` | `#DC5555` | `#DC5555` | Errors, destructive confirmations |

---

## 3. Typography
- **Font stack:** `'Inter', 'Geist', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif`
- **Monospace:** `ui-monospace, 'SF Mono', 'Cascadia Code', Consolas, monospace`
- **Numerals:** `tabular-nums` applied to KPI metrics, scores, ranks, timers, file sizes, and pagination counts.
- **Hierarchy:** Page title (`text-2xl sm:text-3xl font-bold tracking-tight`), Section heading (`text-lg font-semibold`), Card title, Label (`text-xs font-semibold`), Micro category headers (`text-[10px] uppercase tracking-[0.08em]`).

---

## 4. Layout, Radii, Shadows & Motion
- **Layout dimensions:** Expanded sidebar `16rem` (`w-64`), collapsed sidebar `4.25rem` (`w-[4.25rem]`), sticky topbar `4rem` (`h-16`).
- **Z-index layers:** `base: 0`, `sticky: 20`, `sidebar: 30`, `overlay: 40`, `modal: 50`, `palette: 60`, `toast: 70`.
- **Border radii:** `sm` (`0.375rem`), `md` (`0.5rem`), `lg` (`0.625rem`), `xl` (`0.875rem`), `2xl` (`1.125rem`), `full`.
- **Shadows:** Restrained layered elevation (`xs`, `sm`, `md`, `lg`, `xl`).
- **Motion:** Subtle Framer Motion transitions (`duration: 0.14s–0.35s`) honoring `@media (prefers-reduced-motion: reduce)` in [index.css](file:///c:/Users/sukes/OneDrive/Desktop/IIT%20PATNA/HackN/MockMate%20Hire/Frontend/src/index.css).

---

## 5. Reusable UI Components
Exported from [index.js](file:///c:/Users/sukes/OneDrive/Desktop/IIT%20PATNA/HackN/MockMate%20Hire/Frontend/src/components/ui/index.js):

- **Core primitives:** `Button`, `IconButton`, `Input`, `Select`, `SearchInput`, `Badge`, `StatusBadge`, `Card`, `CardTitle`, `CardDescription`, `Avatar`, `Tabs`, `Pagination`, `Table` suite, `Modal`, `ConfirmationDialog`, `EmptyState`, `ErrorState`, `Skeleton` / `SkeletonCard` / `SkeletonTable`, `Spinner` / `LoadingScreen`, `Toast`.
- **Layout & productivity:** `Breadcrumb`, `PageHeader`, `MetricCard`, `CommandPalette` (`Ctrl+K` / `Cmd+K`, navigation-only), `NotificationMenu` (honest empty state — zero fabricated alerts), `ThemeToggle` (`localStorage` persisted `light` / `dark` via `[data-theme="dark"]`).
- **Brand:** `BrandLogo` and `BrandMark` (supports `inverted` variant for dark surfaces such as the split-screen auth panel).

---

## 6. Accessibility & Responsiveness
- Skip-to-content links in both `DashboardLayout` and `CandidateLayout`.
- Visible `:focus-visible` outlines, keyboard navigation for `CommandPalette` (`↑/↓`, `Enter`, `Escape`) and `NotificationMenu` (`Escape`).
- Accessible ARIA labels on icon-only controls, tab lists, dialogs, and alerts.
- `prefers-reduced-motion` respected globally.
- Mobile-first drawer sidebars, responsive table scroll wrappers (`overflow-x-auto`), and mobile-friendly interview workspace.
