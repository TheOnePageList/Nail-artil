# Nail With Zee — Studio-enhanced demo

This is the original modular booking-site prototype, with a real local Studio preview. The existing services, prices, photos, business information and brand colours have been retained. The site is a demo, not a live booking service.

## Start here (Windows)

1. Extract the entire ZIP into a normal folder. Do not open files from inside the ZIP.
2. If you do not have Python 3, install it from python.org (enable **Add Python to PATH** during installation).
3. Double-click **studio.bat**. Studio opens in your browser at `http://127.0.0.1:8765/studio.html`. Keep the command window open while editing.
4. Choose a section on the left and edit its fields. The preview uses the same Python renderer as the final site. Use **Open preview window** for a wider, separate live window or **Mobile** for a narrower viewport.
5. **Save draft** saves a browser-local draft. **Export JSON** downloads a portable config. **Publish locally** validates the config and rebuilds `index.html`, retaining the previous config as `config.previous.json`. Publishing locally does not upload anything online.

On macOS, use `studio.command` (or run `python3 studio_server.py` from the folder). On Linux, run `python3 studio_server.py`. If port 8765 is already in use, run `python studio_server.py 8766` instead. Ctrl+C stops the local server. If your browser does not open automatically, copy the URL from the terminal. The launcher binds to loopback only. Use only configurations and project files you trust.

Opening `studio.html` directly still allows configuration editing and export, but its preview is the last built website, not live. The local launcher is required for live rendering, pop-out updates and one-click publishing.

## Typography and layout

- Typography sizes are in pixels (9–64). Defaults now use 15px body, 14px card descriptions, 13px metadata, 12px small print and 15px buttons. Heading defaults and the original font pair are preserved.
- Open any service to set optional individual title, description and disclaimer sizes. Blank means use the default. Overrides follow services when reordered, duplicated or removed using Studio.
- Layout: choose list or photo cards, set the shared page width, and configure the pop-up's maximum width and image ratio. On small screens cards stack and service information wraps.
- Brand identity, colours, section visibility, hero settings, pricing, services, add-ons and booking channel all feed the real renderer. Select the relevant Studio section to move the preview to it. Service details can open automatically while editing.
- Custom Google Fonts require an internet connection; local fallback fonts are available. The bundled utilities stylesheet, images, filters, slider and service pop-ups do not require Tailwind's CDN.

## Project structure

- `studio.html`, `studio.css`, `studio.js`: Studio interface and controls.
- `studio_server.py`: local preview/publish API, calls `build.py` with a temporary configuration for each preview (does not change the published site).
- `config.json`: single published source of website content and design settings.
- `build.py`: normalises configuration, renders the component templates and assembles the final HTML.
- `components/`: modular site markup, design CSS and bundled utility CSS (Tailwind CSS MIT license included).
- `js/`: site behaviours (theme, carousel, search/filter, booking pop-up).
- `index.html`: generated website. Open directly or rebuild via `python build.py`, `build.bat` or `build.command`.
- Root JPG/PNG/ICO files: original image assets.

If you add a new utility class to a component, regenerate/extend `components/utilities.css` or implement the rule in `components/theme.css`. Existing layout widths and typography use CSS variables / explicit rules so the normal Studio controls do not require regenerating utilities.

## Verification

The packaged website was rebuilt and its generated scripts checked. Chromium checks using the built HTML confirmed light-mode default, 13 services, category filtering, service pop-up, option/add-on totals, 23px typography override, photo-card layout, 900px column width, telephone booking destination, disabled sections and 320px document width without horizontal overflow. The local render API was exercised separately via HTTP. The sandbox browser blocked navigation to localhost, so full Studio-to-iframe and separate-window behaviour could not be tested end to end here. Google Fonts loading, sending a WhatsApp message, real appointment availability and actual Windows/macOS launcher execution were not tested. Booking remains a request, not a confirmed appointment or a payment system.

### Responsive editorial update

The shared builder now includes `components/responsive.css`, an isolated responsive styling layer for the website and Studio preview. It uses the existing font, colour and layout tokens; mobile gutters, navigation, category tabs, price-list rows, image sizing and booking-sheet geometry reflow at the phone breakpoint. The design intentionally uses neutral category and social labels rather than multiple competing colours. The published defaults use 26px section headings, 18px service titles, a responsive hero height and a slower 6.5-second slideshow. Adjust these in Studio as before.

Studio device presets render at 320, 390, 430, 768 and 1024 CSS pixels. If the panel is narrower, only the displayed preview is scaled; the page still receives the selected viewport width. The separate preview window requests the selected width, subject to browser window restrictions. The displayed screenshots were tested in Chromium using bundled images and fallback fonts because external font loading and direct local navigation were restricted in the testing environment.

## Responsive stability and booking correctness update

- Theme changes use a dedicated colour-only path and synchronize between the embedded preview and separate preview window. Changing preview theme does not reopen the booking dialog or reset chosen options. Published theme preference remains independent of draft preview theme.
- Mobile layouts reflow text and prices instead of forcing fixed widths. On very narrow phones, prices move onto their own line; longer category labels, service names and descriptions wrap without truncation. Booking fields and add-on prices reflow as needed. Desktop scrollbar space is reserved to reduce layout jumps when opening the booking dialog.
- Corrected service data binding in the builder: each service now carries its own base price, options, add-ons and disclaimer, rather than inheriting the last service's data. Price-on-request services no longer expose a numeric base price in their booking total. Downloaded quotes include fixed-price services and add their reference to the booking link; opening another service clears that reference.
- Validation: Chromium exercised all 13 service prices and option counts, filters/search, slider controls, appointment selection, add-on totals, quote download, Escape dismissal, and in-place theme/viewport changes. Default list layout checked at 320, 359, 390, 430, 639, 640, 768, 1024 and 1440 CSS px in both themes. Long-title/long-description, large-font and price-on-request stress tests passed at six widths in both list and card variants. The local preview rendering API returned successful responses. The browser environment blocked direct HTTP/file navigation, so browser tests used generated HTML with inline bundled assets and fallback fonts; real Studio pop-out synchronization, external destinations and native mobile Safari remain to be checked on a real device. Quotes are requests, not confirmed bookings.


## Typography & font pairings
Open **Typography & font pairings** in Studio. Browse 28 curated combinations by style, search by font or apply a preset. Four roles are independent: brand signature (`design.brandFont`), hero tagline (`design.heroFont`), headings (`design.headingFont`) and body (`design.bodyFont`). Blank brand/hero values inherit the headings. `design.brandCase` chooses original spelling (`name`) or the configured uppercase brand (`upper`). Signature presets can apply suggested brand and hero sizes; uncheck that option to keep existing sizes. Per-text overrides still take precedence. Save your own combination in the custom pairing panel. The original Playfair Display / Quicksand configuration remains the published default.

`font-catalog.json` is the built-in catalogue; `components/typography.css` applies role-specific CSS after responsive styling. Studio specimens load fonts as they become visible; the website requests only distinct selected families. Custom font names use weight 400 unless listed in the catalogue. Fonts come from Google Fonts over the internet; if unavailable, readable system fallbacks are used. No font binaries are bundled. Existing imported configurations inherit missing role fields; built-in presets remain available even when an old config includes its own library.

## Contact links, icon library and component refinement

In **Contact buttons**, choose Icons only, Words only or Icons and words; then select Accent, Monotone, Original brand colours or Custom per link. The 26 SVG glyphs in `icon-catalog.json` are bundled locally and used by both Studio and the generated site. All ten standard destinations have defaults; custom links use a generic link glyph if an unknown icon is selected. Original colours use recognizable social-brand hues with theme-aware contrast variants; utility icons remain neutral. Custom colours from older configs are retained and available in Custom mode. The default is Monotone to preserve the prior published look.

Enable Gallery to display a built-in gallery of the existing unique slide and service images, or enter an external URL in Destination override. Price List automatically links to the services section when it is enabled. Other links need their real destination; Studio shows Ready / Missing / Off instead of silently implying all enabled links have URLs. Expand a link to edit its label, destination, icon, colour (in Custom mode) and order. No real Instagram, Facebook, email or website address was invented. The local gallery is inspiration from the existing assets, not a verified portfolio of customer work.

`components/refinements.css` is the final responsive component layer: strips and cards share a flexible grid, corner-aware padded containers, untruncated content, fixed-size contact icon targets and a clearer booking flow. Sharp, soft and rounded styles use the same typography and layout geometry. The internal contact links in the modal close the modal before navigating; local preview fragment links stay in the preview even with its asset base URL.

Verification: Chromium checked the four-icon row at 320–1024px in both themes, built-in gallery navigation and all ten preset glyphs plus a custom fallback. Both service layouts passed long-text checks at 320, 390, 640, 768 and 1024px, for all three corner styles and both themes (60 layout checks), including R80 Classic Manicure and R370 Duo option/add-on totals. Studio contact controls were exercised via the real local renderer with an adapted in-browser API connection. External social destinations, Google Fonts, native mobile Safari and separate-window navigation still require local device testing.
