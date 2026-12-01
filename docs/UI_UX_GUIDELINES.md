# UI/UX Guidelines — AI Journey Maker

## 1. Visual Direction
- **Aesthetic:** Clean, minimal, modern enterprise B2B SaaS (inspired by Linear, Stripe, Vercel). High contrast, generous whitespace, crisp 1px borders, subtle elevation, zero gratuitous gradients.
- **Themes:** Full Light Mode (`#FFFFFF` canvas, `#F8FAFC` subtle surface, `#0F172A` foreground) and Dark Mode (`#09090B` canvas, `#18181B` surface, `#FAFAFA` foreground), switchable via top bar / system preference.
- **Brand Accent:** Indigo-Slate (`#4F46E5` primary, `#4338CA` hover) paired with semantic status tokens:
  - Success / Approved: Emerald (`#10B981`)
  - Warning / Needs Review / Unknown: Amber (`#F59E0B`)
  - Error / Rejected / Contradiction: Rose (`#EF4444`)
  - Recording Active: Pulsing Crimson indicator (`#DC2626`) with explicit "Recording Active" label.

## 2. Typography & Spacing
- **Font Stack:** `Inter` (UI) + `JetBrains Mono` (step keys, timestamps, UUIDs, API keys).
- **Scale:** Page Title `24px/600`, Section Header `18px/600`, Card Title `15px/600`, Body `14px/400`, Caption/Meta `12px/500`.
- **Spacing:** 4px base grid (`p-4`, `p-6`, `gap-4`, `gap-6`).

## 3. Core Workspace Patterns
- **App Shell:** Left collapsible sidebar (Dashboard, Projects, Capture Center, Processing, Workflows, Review Queue, Exports, Search, Org Admin) + Top context bar (Organization switcher, global Search shortcut, Theme toggle, User menu).
- **Empty, Loading & Error States:** Every data view provides skeleton loaders, actionable empty states with primary CTA, and structured error banners with retry actions.
- **Journey Builder (React Flow):** 3-pane workspace — Node palette/version bar (top), React Flow interactive canvas (center), Step & Evidence Inspector drawer (right).
- **QA Interactive Viewer:** Distraction-free two-column layout — Step list & progress rail (left) + Active step card with screenshot, observed vs expected comparison, business rules, and evidence drawer (right).
