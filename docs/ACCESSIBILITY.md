# Accessibility qualification

## Automated evidence

- Full application semantic smoke with axe-core 4.14.0 against WCAG 2.2 A/AA rules supported by jsdom: no violations.
- ESLint, TypeScript, unit/component tests, and production build pass.
- Chrome 156 checks 320, 390, 768, 1440, and 1920 CSS-pixel viewports: no page-level horizontal overflow or interactive target below 24 px.
- Keyboard traversal reaches language choices, microphone, expandable diagnostics, mute/volume, and glossary controls in DOM order.
- Long unbroken transcript content wraps without expanding the document.
- Permission denial produces an error state, explicit recovery text, and an enabled retry.
- Muted/help/status colors were raised to at least 4.5:1 for normal text in their documented surfaces; native controls retain visible focus.

Color contrast is excluded from the jsdom axe run because jsdom does not calculate rendered colors; it was checked from CSS color pairs. Automated rules are not proof of conformance.

## Manual checklist — unverified

1. Navigate and operate every control with keyboard only; confirm focus is never hidden or trapped.
2. Run VoiceOver on macOS/iOS and NVDA on Windows: verify labels, direction choice, microphone state, errors, transcript updates, diagnostics disclosure, and glossary editing.
3. Zoom browser text to 200% and viewport to 320 CSS px; confirm no control/content loss.
4. Test reduced motion, high contrast/forced colors, and increased OS text size.
5. Deny then grant microphone permission; unplug/reconnect the input; confirm error and focus recovery.
6. Verify live updates do not continuously interrupt screen-reader speech.

Status: **UNVERIFIED** because no screen reader or physical device was available. Chrome automation used synthetic permission denial only.
