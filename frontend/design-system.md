# autoVD Design System

## Overview
autoVD is an AI-powered data pool management system. The design draws inspiration from:
- **Mem0**: Deep, sophisticated dark interface
- **Claude**: Warm purple/indigo accents with clean typography
- **ChatGPT**: Green success accents, minimal chrome

## Color Palette

### Primary - AI Purple (Claude-inspired)
- **Primary**: `#7C3AED` (Violet-600)
- **Primary Light**: `#8B5CF6` (Violet-500)
- **Primary Dark**: `#6D28D9` (Violet-700)
- **Primary Glow**: `rgba(124, 58, 237, 0.3)`

### Secondary - Deep Space
- **Background**: `#0A0A0F` (Near black with blue tint)
- **Surface**: `#12121A` (Elevated dark)
- **Card**: `#1A1A24` (Card background)
- **Card Elevated**: `#22222E` (Hover state)

### Accent - Success Green (ChatGPT-inspired)
- **Accent**: `#10B981` (Emerald-500)
- **Accent Light**: `#34D399` (Emerald-400)
- **Accent Dark**: `#059669` (Emerald-600)
- **Accent Glow**: `rgba(16, 185, 129, 0.3)`

### Text Colors
- **Foreground**: `#F8FAFC` (Slate-50, primary text)
- **Foreground Muted**: `#94A3B8` (Slate-400, secondary text)
- **Foreground Subtle**: `#64748B` (Slate-500, tertiary)

### Border & Dividers
- **Border**: `rgba(255, 255, 255, 0.08)`
- **Border Hover**: `rgba(255, 255, 255, 0.15)`
- **Ring**: `#7C3AED` (Focus ring)

### Semantic Colors
- **Destructive**: `#EF4444` (Red-500)
- **Warning**: `#F59E0B` (Amber-500)
- **Info**: `#3B82F6` (Blue-500)

## Typography

### Font Families
- **Display/Heading**: `Inter` - Clean, modern sans-serif
- **Body**: `Inter` - Highly readable
- **Monospace**: `JetBrains Mono` - For code, logs, data

### Type Scale
| Element | Size | Weight | Line Height |
|---------|------|--------|-------------|
| Display | 48px | 700 | 1.1 |
| H1 | 32px | 700 | 1.2 |
| H2 | 24px | 600 | 1.3 |
| H3 | 20px | 600 | 1.4 |
| Body | 16px | 400 | 1.5 |
| Body Small | 14px | 400 | 1.5 |
| Caption | 12px | 500 | 1.4 |
| Code | 14px | 400 | 1.6 |

## Spacing System
8px base unit
- `xs`: 4px
- `sm`: 8px
- `md`: 16px
- `lg`: 24px
- `xl`: 32px
- `2xl`: 48px
- `3xl`: 64px

## Border Radius
- `sm`: 6px
- `md`: 10px
- `lg`: 16px
- `xl`: 24px
- `full`: 9999px

## Shadows & Effects

### Elevation Scale
```css
--shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.4);
--shadow-md: 0 4px 6px -1px rgba(0, 0, 0, 0.4), 0 2px 4px -1px rgba(0, 0, 0, 0.3);
--shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.5), 0 4px 6px -2px rgba(0, 0, 0, 0.3);
--shadow-glow-primary: 0 0 20px rgba(124, 58, 237, 0.4);
--shadow-glow-accent: 0 0 20px rgba(16, 185, 129, 0.4);
```

### Glass Effect
```css
--glass-bg: rgba(18, 18, 26, 0.8);
--glass-border: rgba(255, 255, 255, 0.08);
--glass-blur: blur(12px);
```

## Button System

### Primary Button
- Background: `#7C3AED` (Primary)
- Text: `#FFFFFF`
- Hover: `#8B5CF6` with subtle glow
- Active: Scale 0.98
- Disabled: Opacity 0.5, no pointer events
- Loading: Spinner replaces text

### Secondary Button
- Background: `rgba(124, 58, 237, 0.1)`
- Border: `rgba(124, 58, 237, 0.3)`
- Text: `#A78BFA`
- Hover: Background increases to 0.2

### Ghost Button
- Background: Transparent
- Text: `#94A3B8`
- Hover: Background `rgba(255, 255, 255, 0.05)`

### Accent Button (Success/CTA)
- Background: `#10B981`
- Text: `#FFFFFF`
- Glow effect on hover

### Destructive Button
- Background: `#EF4444`
- Text: `#FFFFFF`

### Button Sizes
- `sm`: Height 32px, Padding 12px 16px, Text 14px
- `md`: Height 40px, Padding 16px 20px, Text 16px
- `lg`: Height 48px, Padding 20px 28px, Text 18px

### Button States
| State | Transition | Effect |
|-------|------------|--------|
| Default | - | - |
| Hover | 150ms | Background lighten, subtle glow |
| Active | 100ms | Scale 0.98, background darken |
| Focus | - | Ring 2px primary, offset 2px |
| Disabled | - | Opacity 0.5, cursor not-allowed |
| Loading | - | Spinner, text hidden |

## Progress & Logging UI

### Progress Bar
- Height: 4px (thin) or 8px (standard)
- Background: `rgba(255, 255, 255, 0.1)`
- Fill: Gradient from Primary to Accent
- Animated: Subtle pulse on active

### Step Indicator
- Circle: 24px diameter
- Active: Primary color with glow
- Completed: Accent color with checkmark
- Pending: Muted border only

### Log Entry
- Timestamp: Monospace, muted color
- Level Icon: Color-coded (info=blue, warn=amber, error=red, success=green)
- Message: Body text
- Container: Card with subtle border

### Toast Notification
- Position: Top-right
- Auto-dismiss: 5 seconds
- Types: success (green), error (red), warning (amber), info (blue)
- Animation: Slide in from right, fade out

## Filter Controls

### Filter Bar
- Layout: Horizontal scroll on mobile, grid on desktop
- Background: Glass effect (blur + transparency)
- Sticky: Yes, below navbar

### Filter Chip
- Height: 32px
- Border radius: full
- Unselected: Border only, muted text
- Selected: Primary background, white text
- Remove button: X icon on right

### Filter Slider
- Track: Muted background
- Fill: Primary gradient
- Thumb: 20px circle, white with primary border
- Value label: Above thumb

### Range Input
- Dual thumb for min/max
- Labels below track

### Manual Adjustment Controls
- Stepper: +/- buttons flanking value
- Direct input: Click to edit number
- Reset button: Returns to default

## Logo Design

### autoVD Logo Concept

**Concept**: "Auto Visual Data" - represents automated data flowing and processing

**Design Elements**:
1. **Shape**: Abstract "VD" monogram or infinity-like loop suggesting data flow
2. **Colors**:
   - Primary: AI Purple gradient
   - Accent: Green highlight for the "auto/active" aspect
3. **Style**: Modern, minimal, slightly futuristic

**Logo Mark** (Text-free symbol):
- Abstract geometric shape combining:
  - A stylized "A" for Auto
  - Flowing lines representing data streams
  - Subtle circuit/connection nodes

**Wordmark**: "autoVD"
- Font: Inter Bold
- "auto": Regular weight, muted color
- "VD": Bold, primary purple gradient

**Icon-only version** (for favicon, mobile):
- 24x24 or 32x32 simplified mark
- Purple primary with green accent dot

## Animations

### Timing
- Micro-interactions: 150ms
- State changes: 200ms
- Page transitions: 300ms
- Loading pulse: 1.5s (infinite)

### Easing
- Enter: `cubic-bezier(0.16, 1, 0.3, 1)` (ease-out)
- Exit: `cubic-bezier(0.7, 0, 0.84, 0)` (ease-in)
- Hover: `cubic-bezier(0.4, 0, 0.2, 1)`

## Accessibility

- Focus rings: 2px primary ring, 2px offset
- Contrast: Minimum 4.5:1 for body text
- Touch targets: Minimum 44x44px
- Reduced motion: Respect `prefers-reduced-motion`

## Dark Mode Implementation

The design is inherently dark-mode-first. If light mode is needed:
- Invert the background hierarchy
- Adjust text to slate-900 on white
- Keep accent colors the same
