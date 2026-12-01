# Design system

Stage 3.3 applies one visual system to the existing React application. It does not change the API, the solver, or the database.

## Palette

Light surfaces use warm ivory `#F8F5EF`, white cards `#FFFFFF`, petroleum blue `#14353F`, muted bronze `#B18A50`, soft sand `#EADCC7`, and muted slate `#526168`.

Dark surfaces are layered: midnight page `#102126`, deep slate cards `#1B3037`, and a darker workspace rail. Text is soft ivory `#F3F0E9`. Secondary copy stays a cool grey, `#B7C5C8`. Champagne `#CDBA96` is reserved for rules, signals, and the outline action.

## Type

Manrope is the interface face. Kannada text uses Noto Sans Kannada through the `lang="kn"` attribute. Both faces are served from Google Fonts under the SIL Open Font License.

## Theme

The choice is `light`, `dark`, or `system`, stored in `localStorage` under `swachhasetu.theme`. A visitor with no saved choice starts in light mode. A small script in `index.html` applies the choice before React paints. Changing theme does not clear the auth session or the selected scenario, which stays in `sessionStorage`.

## Homepage

The public homepage is accepted and is not redesigned in later Stage 3.3 steps. It keeps the Fintech-adapted composition, SetuPulse, the isometric truck, miniature vehicles, and the collection-route demonstration.

## LiveOrb

The LiveOrb in this repository is an original SVG brand mark. Interaction ideas such as pointer gaze and idle glance follow a supplied reference text that did not include a license, so the reference component was not copied. Interactive LiveOrb is used on the public header and authentication pages. Operational shells use a compact, non-interactive mark. It is branding, not a chatbot.

## Authentication

Sign-in and registration share a two-column composition on wide viewports and a stacked form on small screens. Password fields include a show/hide control. Public registration still creates a citizen account only. There is no social login.

## Authenticated shell

Supervisor and administrator workspaces use a collapsible petroleum rail on desktop and a horizontally scrolling page strip on small screens. Citizen, worker, and driver workspaces use a compact bottom bar on small screens and the same rail on large screens. The header holds theme and account actions only. No notification bell or global search is shown.

## Role screens

Citizen, worker, and driver overviews are short, mobile-first, and labelled when a workflow is planned. Supervisor operations use metric cards from stored scenario counts, not municipal totals. Operational tables stay tables and scroll horizontally on small screens. The Route Planner is map-first on wide screens, with stored-geometry playback labelled as simulated. Synthetic networks stay as stop lists and are not drawn over tiles.

Public authentication headers clip rather than overflow at 320 px. The wordmark on the homepage may crop inside the framed footer; that is decorative, not a layout defect.

## Motion

Operational dashboards do not use continuous decorative animation. Route playback is a user-started step through stored geometry. Reduced motion disables LiveOrb idle motion and homepage pulse motion.
