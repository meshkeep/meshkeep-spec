# App identity

The look of the Meshkeep apps, as distinct from MeshCore Open, which they fork. Implements the design half of issue #187. The brand source is [logo.svg](logo.svg): a peach `#FFB39B` speech bubble that is also a keep, on plum `#36283D`.

The people using it are marshals at outdoor events: phone in one hand, often in sunlight, sometimes in gloves, reading at a glance between runners. So the look is calm and high-contrast, text is larger than Material's defaults, targets are larger, and a message's delivery state reads from colour, shape, icon and words together.

![Channel screen, light](mockups/channel-light.png) ![Channel screen, dark](mockups/channel-dark.png)

![Message states](mockups/states.png)

Mockup sources: [channel.html](mockups/channel.html), [states.html](mockups/states.html). Rendered at Pixel 7 size (412 x 915 dp).

## Direction

- Plum and peach are the whole palette. Light mode uses plum for actions and peach for your own messages, the logo's own pairing. Dark mode swaps them: peach actions on plum-black surfaces.
- Surfaces are tinted plum, never neutral grey or slate. Text is plum-black on light and plum-white on dark.
- One memorable element: the keep mark from the logo is the Stored glyph. When a depot holds your message, the app shows the same shape as its icon.
- IBM Plex Sans throughout, the face the wordmark is drawn in.
- Rounded rectangles, not pills. Message bubbles have one tight corner on the sender's side, echoing the logo's tail.

## Colour

Material 3 `ColorScheme` values. Every role is set explicitly; nothing is left to `ColorScheme.fromSeed`, which would drift with Flutter versions.

| Token | Light | Dark |
|---|---|---|
| primary | `#36283D` | `#FFB39B` |
| onPrimary | `#FFFFFF` | `#36283D` |
| primaryContainer | `#FFB39B` | `#55384A` |
| onPrimaryContainer | `#36283D` | `#FFDBCF` |
| secondary | `#6B5872` | `#D4C0DA` |
| onSecondary | `#FFFFFF` | `#392C3F` |
| secondaryContainer | `#EBDDEF` | `#514356` |
| onSecondaryContainer | `#2A1F30` | `#F0DCF5` |
| tertiary | `#2E6A65` | `#8FD3CA` |
| onTertiary | `#FFFFFF` | `#003733` |
| tertiaryContainer | `#BFEBE4` | `#1F504C` |
| onTertiaryContainer | `#00201D` | `#ABF0E6` |
| error | `#B3261E` | `#FFB4AB` |
| onError | `#FFFFFF` | `#690005` |
| errorContainer | `#F9DEDC` | `#93000A` |
| onErrorContainer | `#410E0B` | `#FFDAD6` |
| surface | `#FBF8FB` | `#1A1320` |
| surfaceContainerLowest | `#FFFFFF` | `#140E19` |
| surfaceContainerLow | `#F5F0F5` | `#211928` |
| surfaceContainer | `#EFE9F0` | `#261D2C` |
| surfaceContainerHigh | `#E9E2EB` | `#302636` |
| surfaceContainerHighest | `#E2DAE4` | `#3B3041` |
| onSurface | `#1F1724` | `#F1E9F2` |
| onSurfaceVariant | `#4E4354` | `#CFC2D3` |
| outline | `#7D7082` | `#998C9D` |
| outlineVariant | `#CFC4D2` | `#4D4252` |
| inverseSurface | `#34293A` | `#F1E9F2` |
| onInverseSurface | `#F6EEF7` | `#34293A` |
| inversePrimary | `#FFB39B` | `#36283D` |
| shadow, scrim | `#000000` | `#000000` |

Use of roles:

- Your own message bubble: primaryContainer with onPrimaryContainer text. In dark mode it also has a 1 dp border `#8E6470` (3.63:1 against surface), since the bubble fill alone is close to the other bubbles.
- Other people's bubbles: surfaceContainerHigh with onSurface text and a 1 dp outlineVariant border, since the fill alone is only 1.20:1 (light) and 1.26:1 (dark) against surface and its edge would vanish in sunlight. Sender time in onSurfaceVariant.
- App bar and screen: surface. Status strip under the app bar ("Checked with depot at 10:42"): surfaceContainerLow with onSurfaceVariant.
- Composer field: surfaceContainerHigh. Send button: primary with onPrimary.
- tertiary (teal) is reserved for Stored and other "held safely" signals. It is the only cool hue, so it reads as different from everything else at a glance.

### Contrast

WCAG 2.2 ratios, computed from the hex values above (relative luminance, sRGB). AA needs 4.5 for body text and 3.0 for large text and non-text UI. Every text pair passes AA; most pass AAA (7.0).

| Text | On | Light | Dark |
|---|---|---|---|
| onSurface | surface | 16.51 | 15.27 |
| onSurface | surfaceContainerHigh | 13.71 | 12.14 |
| onSurface | surfaceContainerHighest | 12.75 | 10.49 |
| onSurfaceVariant | surface | 8.84 | 10.63 |
| onSurfaceVariant | surfaceContainerHigh | 7.34 | 8.45 |
| onSurfaceVariant | surfaceContainerHighest | 6.82 | 7.31 |
| primary | surface | 13.04 | 10.51 |
| primary | surfaceContainerHighest | 10.07 | 7.22 |
| onPrimary | primary | 13.75 | 7.97 |
| onPrimaryContainer | primaryContainer | 7.97 | 7.94 |
| onSecondary | secondary | 6.43 | 7.69 |
| onSecondaryContainer | secondaryContainer | 12.06 | 7.11 |
| onTertiary | tertiary | 6.24 | 7.74 |
| onTertiaryContainer | tertiaryContainer | 13.25 | 7.07 |
| error | surface | 6.20 | 10.68 |
| error | surfaceContainerHighest | 4.79 | 7.34 |
| onError | error | 6.54 | 7.72 |
| onErrorContainer | errorContainer | 12.77 | 7.24 |
| onInverseSurface | inverseSurface | 12.13 | 11.60 |
| inversePrimary | inverseSurface | 7.99 | 11.57 |

| Non-text | On | Light | Dark |
|---|---|---|---|
| outline | surface | 4.42 | 5.69 |
| outline | surfaceContainerHigh | 3.67 | 4.53 |

outlineVariant is decorative (dividers) and is not held to 3:1.

### Message states

Each own message shows one state chip, right-aligned under the text. The chip carries an icon and the word, so colour is never the only signal. Labels are the app's existing strings (`lib/meshkeep/ui/strings.dart`). Chips are 28 dp tall, radius 8, 14 sp Medium, 1.5 dp border.

Two kinds of chip: transitional states are outlined (ink colour for border, icon and text, no fill); settled states that matter are filled. Held is the only one the marshal must act on, so it is the strongest, with a Try again button beside it. Expired is outlined with a dashed border.

| State | Label | Icon | Light | Dark |
|---|---|---|---|---|
| Queued | Queued | clock | outlined, ink `#4E4354` | outlined, ink `#E3D7E6` |
| Sent | Sent | single tick | outlined, ink `#24376A` | outlined, ink `#C9D5FF` |
| Waiting | Waiting for a depot | hourglass | outlined, ink `#5C4100` | outlined, ink `#FFD873` |
| Stored | Stored (n) | the keep mark | fill `#2E6A65`, ink `#FFFFFF` | fill `#8FD3CA`, ink `#003733` |
| Held | No depot in reach | pause in circle | fill `#8C1D4B`, ink `#FFFFFF` | fill `#FFB0C8`, ink `#5E1131` |
| Expired | Expired | cross | dashed outline, ink `#554A5A` | dashed outline, ink `#BBAFBF` |

Contrast of each chip. Outlined chips sit on your own bubble (primaryContainer), so that is the background that counts; surface is shown for chips used elsewhere (a message detail screen, the export preview).

| State | Light: text | Light: chip vs bubble | Dark: text | Dark: chip vs bubble |
|---|---|---|---|---|
| Queued | 5.40 on bubble, 8.84 on surface | - | 7.38 on bubble, 13.07 on surface | - |
| Sent | 6.65 on bubble, 10.89 on surface | - | 7.04 on bubble, 12.48 on surface | - |
| Waiting | 5.51 on bubble, 9.01 on surface | - | 7.47 on bubble, 13.23 on surface | - |
| Stored | 6.24 on fill | 3.62 | 7.74 on fill | 6.02 |
| Held | 8.78 on fill | 5.09 | 7.68 on fill | 6.00 |
| Expired | 4.84 on bubble, 7.93 on surface | - | 4.87 on bubble, 8.63 on surface | - |

Markers in the message list (Message missing, Messages may be missing, Unreadable message, Earlier messages on the depot) are onSurfaceVariant text, 14 sp, centred between two dashed outline rules. Earlier messages on the depot puts an outlined Load button in place of the right-hand rule. Notices (`session.notice`) use error.

## Typography

IBM Plex Sans, bundled as unmodified static TTFs: Regular (400), Italic (400), Medium (500), SemiBold (600). Licence: SIL Open Font License 1.1, which allows bundling in an app of any licence; ship `OFL.txt` beside the fonts as upstream already does for Inter. "Plex" is a Reserved Font Name, so the files must not be modified or subset and then shipped under that name; Flutter bundles font assets as-is, so this holds unless someone adds a subsetting step. Source: https://github.com/IBM/plex (release `@ibm/plex-sans`).

Why Plex: the wordmark is drawn in Plex Sans SemiBold, so the app and the brand share one face. It has open apertures, a tall x-height, and distinct `1 l I` and `0 O`, which suits callsigns, checkpoint numbers and times read at arm's length. It is visibly different from upstream's Inter. Figures are set tabular (`FontFeature.tabularFigures()`) wherever times or counts align.

No monospace face is added. Hex prefixes and other IDs use Plex Sans with tabular figures. Upstream's bundled JetBrains Mono may stay for upstream screens that already use it.

Type scale (sp, line height in brackets). Sizes are larger than Material's defaults for glance-reading, and all scale with the system text size.

| Role | Size | Weight | Used for |
|---|---|---|---|
| titleLarge | 22 (28) | 600, tracking -0.2 | app bar title |
| titleMedium | 18 (24) | 600 | sheet and dialog titles |
| bodyLarge | 18 (26) | 400 | message text, composer |
| bodyMedium | 16 (22) | 400 | lists, settings, dialogs |
| bodySmall | 14 (20) | 400 | status strip, markers |
| labelLarge | 15 (20) | 600 | buttons, sender name |
| labelMedium | 14 (18) | 500 | state chips, times |
| labelSmall | 13 (16) | 500 | rare; nothing a marshal must read |

Nothing a marshal must read goes below 14 sp.

## Shape and density

- Radii: 8 (chips), 12 (buttons, menus), 16 (inputs, send button, cards), 18 (bubbles, sheets, dialogs). Buttons are rounded rectangles, not pills.
- Bubbles: 18 on three corners, 4 on the sender's bottom corner (bottom-left for others, bottom-right for you).
- Touch targets: 56 dp minimum for primary actions (send, Try again, menu), 48 dp for everything else. Try again is a 56 dp tall outlined button, not a small button inside a larger hit area. Material's default is 48; the extra helps gloved fingers.
- Density: `VisualDensity.standard` on every platform, including desktop. No compact density.
- Elevation: none. Separation is by tone and 1 dp outlineVariant borders, which survive sunlight better than shadows.
- Motion: Flutter's defaults for page transitions; no ink sparkle (use `InkRipple`). A new state chip cross-fades in 150 ms; nothing else animates on its own.

## App icon

Generated from [logo.svg](logo.svg) by [icons/render.py](icons/render.py) into [icons/](icons/). The intermediate SVGs are in [icons/src/](icons/src/). Mark proportions below are the mark's width as a fraction of the canvas.

- Android adaptive (API 26+): background is the colour `#36283D` (`@color/ic_launcher_background`). Foreground `ic_launcher_foreground.png` on a transparent 108 dp canvas, mark 44% wide and centred, so its whole outline sits inside the 66 dp safe circle with about 1 dp to spare for launcher motion; no `<inset>` in `ic_launcher.xml`. Densities: 108, 162, 216, 324, 432 px (`android/drawable-*`).
- Android monochrome (API 33 themed icons): `ic_launcher_monochrome.png`, same geometry as the foreground, alpha only. Add `<monochrome android:drawable="@drawable/ic_launcher_monochrome"/>` to `ic_launcher.xml`.
- Android legacy (below API 26): `mipmap-*/ic_launcher.png` (rounded square, radius 22%) and `ic_launcher_round.png` (circle, mark 56%), 48 dp: 48, 72, 96, 144, 192 px.
- Android notification: `ic_stat_notification.png`, white silhouette on transparent, mark filling the 20 dp live area of 24 dp: 24, 36, 48, 72, 96 px.
- Play Store: `android/play-store-512.png`, full bleed (Play applies its own mask).
- iOS: full bleed, no alpha channel, no rounded corners (iOS masks them). All sizes in `ios/`, named as in the Xcode `AppIcon.appiconset`: 20, 29, 40, 50, 57, 60, 72, 76, 83.5 pt at their scales, plus 1024 px. Mark 62.5% wide, as in the logo.
- macOS: 824 px rounded square (radius 185) centred on a transparent 1024 canvas, per the macOS icon grid: 16, 32, 64, 128, 256, 512, 1024 px.
- Windows: `windows/app_icon.ico` with 16, 24, 32, 48, 64, 128, 256 px, rounded square.
- Linux: `linux/meshkeep-256.png`, `meshkeep-512.png`, rounded square.
- Web: `favicon.png` (32), `Icon-192.png`, `Icon-512.png` (rounded square, purpose any), `Icon-maskable-192.png`, `Icon-maskable-512.png` (full bleed, mark 54% so it stays inside the 80% safe circle), `apple-touch-icon.png` (180, no alpha). Manifest `background_color` and `theme_color` `#36283D`; `index.html` `theme-color` `#FBF8FB` (light) and `#1A1320` (dark).

At 16 px the mark's two text lines merge into a single bar; the keep outline still reads. No separate small-size glyph is needed.

## Splash

One splash for light and dark: plum `#36283D` with the peach mark centred. It continues the icon the user just tapped, then the app fades to its own surface.

- Android 12+ (`values-v31/styles.xml`): `windowSplashScreenBackground` `#36283D`, `windowSplashScreenAnimatedIcon` `@drawable/splash_icon` (peach mark 46% wide on a transparent 288 dp canvas, inside the 192 dp circle; 288 to 1152 px), no icon background.
- Android below 12: `launch_background.xml` (both `drawable` and `drawable-v21`) is a plum layer with `splash_icon` centred. Today it is white.
- iOS: `LaunchScreen.storyboard` background `#36283D` with `LaunchImage` centred at 160 pt (`ios/LaunchImage.png`, `@2x`, `@3x`).
- Web: the pre-Flutter loading background in `index.html` is `#36283D`.
- Status and navigation bars during splash: light icons.

## Where Meshkeep must differ from upstream

Upstream defaults found in meshkeep-app (`lib/theme/mesh_theme.dart`, `lib/main.dart`, `pubspec.yaml`, `web/`, `android/`), and what Meshkeep does instead:

| Upstream default | Meshkeep |
|---|---|
| Dark slate surfaces `#0B1220` to `#334155`; light grey-blue `#F4F6F8` | plum-tinted surfaces, table above |
| Primary sky blue `#0EA5E9` (dark), `#2F6EA8` (light) | peach (dark), plum (light) |
| Secondary magenta `#DE7FDB`, tertiary amber `#F59E0B` | muted plum secondary, teal tertiary |
| Own bubble dusk blue `#0C4A6E` with border `#0369A1` | peach (light), plum-rose `#55384A` (dark) |
| Inter, plus JetBrains Mono; Instrument Serif named but not bundled | IBM Plex Sans |
| Pill buttons, chips and FAB; radii 6, 10, 14, 18, 24 | rounded rectangles; radii 8, 12, 16, 18 |
| Navigation indicator filled with primary | same rule, so it becomes plum or peach |
| `InkSparkle` splash | `InkRipple` |
| Default theme: system light/dark of the slate-and-blue scheme; user presets Forest, Ocean, Ember, Grape, High Contrast, Paper, Mint, Sky; automatic holiday themes | default: Meshkeep light/dark. The picker and presets stay. Holiday themes do not switch on by themselves: `main.dart` reads `chosenCustomTheme` (the user's choice, ignoring the automatic holiday theme; `app_settings_service.dart`) instead of `activeCustomTheme` |
| Launch background white | plum with the mark |
| Web manifest and `theme-color` `#0B1220` / `#F4F6F8` | `#36283D` manifest, `#FBF8FB` / `#1A1320` theme-color |
| Adaptive icon foreground with a 16% `<inset>`, no monochrome layer | inset baked into the foreground, monochrome layer added |

Already Meshkeep in the app: name "Meshkeep" in the Android label and web manifest, adaptive background `#36283D`, and the mark on every platform icon (meshkeep-app#8). Those icons are replaced by this set, which fixes the safe zone and adds monochrome.

## Implementation footprint

To keep upstream merges small, the colours go in by editing upstream's own definitions in place rather than by adding a parallel theme and rewiring every screen. The implementation touches these upstream files and no others:

- `lib/theme/mesh_theme.dart`: the values in `MeshPalette` (surfaces, lines, ink, accent, own-bubble colours), `MeshFonts.sans` and its fallback, `MeshRadii`, the `ColorScheme` literals in `MeshTheme.light()` and `MeshTheme.dark()`, and the splash factory in `_build`. `_build` keeps registering its three theme extensions (`MeshBubbleTheme`, `MeshIconTheme`, `MeshMapTheme`), which upstream widgets read. Because own bubbles differ by mode, `light()` passes `MeshBubbleTheme(me: #FFB39B, meBorder: #FFB39B, meInk: #36283D)` and `dark()` passes `MeshBubbleTheme(me: #55384A, meBorder: #8E6470, meInk: #FFDBCF)` instead of the shared `MeshBubbleTheme.standard`.
- `lib/main.dart`: one line, `activeCustomTheme` to `chosenCustomTheme`.
- `pubspec.yaml`: the IBM Plex Sans font family and the icon generator settings.
- `android/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml` (drop the inset, add the monochrome layer), `values-v31/styles.xml` (new, Android 12 splash), `drawable/launch_background.xml` and `drawable-v21/launch_background.xml`.
- `ios/Runner/Base.lproj/LaunchScreen.storyboard`.
- `web/index.html` and `web/manifest.json`.
- Generated icon and splash PNGs, replaced in place.

Limit: `MeshPalette` holds one set of colours, used directly (not through the `ColorScheme`) at about 190 sites in 37 upstream files, for example `widgets/mesh_ui.dart`, `widgets/message_bubble_frame.dart` and `screens/contacts_screen.dart`. Those sites take the Meshkeep values once `MeshPalette` is edited, but they are the dark values, so where upstream hard-codes a dark constant on a light screen it stays dark, as it does upstream today. `MapPalette` and `LosPalette` are not changed: they are semantic map and line-of-sight colours drawn over map tiles, not brand colours. Fixing the hard-coded sites is left to upstream or a later issue.

## Out of scope here


The Flutter implementation described above, check-fork guards, the About screen and the website are the implementation half of #187.
