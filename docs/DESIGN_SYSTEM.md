# Design system

This describes the interface for the simple five-role application (D39). The workflow screens stay plain. The brand, motion and homepage carry the visual impression.

## Palette and themes

Tokens live in `frontend/src/index.css` as `--ss-*` variables. Tailwind reads them through `@theme inline`, so `bg-card`, `text-muted` and the others change with the theme.

| Token | Light | Dark |
|---|---|---|
| paper | `#F8F5EF` warm ivory | `#0F1F24` midnight |
| card | `#FFFFFF` | `#172C33` deep slate |
| ink | `#14353F` petroleum | `#F3F0E9` soft ivory |
| brand (primary button) | `#14353F` | `#CDBA96` champagne |
| gold | `#B18A50` muted bronze | `#CDBA96` champagne |

The petroleum rail (`#102126`) and the hero banner stay dark in both themes.

The choice is `light`, `dark` or `system`. It is stored in `localStorage` under `swachhasetu.theme`. A script in `index.html` applies it before React paints. `src/theme/theme.ts` is a small external store, so no provider is needed. In dark mode, map tiles are filtered to match.

Base rules sit in `@layer base` and shared classes (`.btn`, `.card`, `.tab`) in `@layer components`. Tailwind utilities therefore always win. Without this, rules such as `button { color: inherit }` silently overrode utility colours.

## Type

Manrope is the interface face. Kannada text uses Noto Sans Kannada through `lang="kn"`. Both come from Google Fonts under the SIL Open Font License.

## LiveOrb

The LiveOrb (`src/brand/live-orb.tsx`) is the logo everywhere. It is an original SVG. Its interaction ideas follow the supplied reference text, but no code was copied, because that text has no license.

- Its eyes follow the pointer.
- It blinks and glances around when the pointer is idle.
- It squishes when pressed.
- It pauses when off screen and holds still under reduced motion.

It is a brand mark, not a chatbot.

## SetuPulse

`src/brand/SetuPulse.tsx` shows Citizens, Workforce, Fleet and Supervisors connected around the bridge. It has animated signals and a slight pointer parallax. Hovering or tapping a node says what that role does. It appears on the sign-in pages and on the homepage's live pulse section.

## Homepage

The homepage keeps the framed composition adapted from the MIT-licensed Fintech landing reference:

- a circuit board with moving mini vehicles;
- a floating, pointer-tilted collection truck;
- a scroll-lit statement;
- satin feature cards.

All copy describes the real workflow. The "Live city pulse" numbers come from `GET /public/pulse`. That endpoint returns aggregate counts only, cached for 30 seconds.

## Public pages and photographs

The homepage links to three public pages that share `PublicLayout`: the live map (`/map`), the waste guide (`/guide`) and About (`/about`). The homepage adds an "On the ground" photo strip and a "Four bins" guide teaser.

Photographs are openly licensed Wikimedia Commons images, listed in `src/content/photos.ts`. Every photo carries a small author and licence caption, and About has the full credits. Photos illustrate the city and the work. None of them is presented as SwachhaSetu in use.

The map's circle colours are green for cleaned, amber for being cleaned and red for waiting. Cells are about 550 m across, so no report can be located exactly.

## Signed-in shell

- **Desktop (≥1024 px):** a petroleum side rail holding the live logo, the role's few nav items, the theme control and the account menu.
- **Tablet:** a top bar with pill navigation.
- **Phone:** a top bar plus a bottom tab bar.

Each role's home screen opens with a dark hero banner. It shows a greeting, the live orb, the next action and live numbers.

## Choice tiles and chips

`.choice` tiles (with `aria-pressed`) are used for the optional waste type and size. `.chip` shows those values, plus "Waiting 2 days", on supervisor lists. The supervisor's accept dialog opens with a gold-edged "Suggested crew" card.

## Motion

- Pages rise in.
- Lists stagger.
- Stats count up.
- Cards lift on hover.
- Loading uses shimmering skeletons.
- Dialogs slide up as sheets on phones.

`prefers-reduced-motion` turns animation off globally.
