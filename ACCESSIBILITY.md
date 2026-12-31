# Accessibility

Personal AI OS aims to provide a calm, usable, voice-first experience without making voice a requirement. We welcome accessibility feedback from people with different abilities, devices and ways of interacting with software.

## Current design

- A text input is available alongside the voice interface.
- The desktop and compact layouts adapt to screen size. Focused artifacts can be browsed with touch, pointer, explicit controls and keyboard arrow keys.
- The interface provides visible keyboard focus, labeled controls, a status announcement for conversation changes, microphone state and a mute control.
- Changing the local file filter or sort with the keyboard keeps focus on that control, so users can continue navigating without restarting.
- Motion is reduced when the operating system or browser requests reduced motion.
- Camera access is not activated by the project. Microphone access is controlled through the browser.
- Agent proposals, permissions and saved-context sharing are visible owner decisions.

## Tested environments and known limitations

The automated browser smoke tests exercise desktop and compact Chromium layouts, keyboard navigation, mocked microphone state, and text fallback. The Python/API suite runs on Python 3.10–3.13.

Real speech recognition and synthesis vary by browser, language, device and service availability. Some browsers may not support speech recognition or may use a remote voice service. The project does not currently claim WCAG conformance, comprehensive assistive-technology testing, or support for every browser. Screen-reader interoperability, contrast, focus order, zoom behavior, switch access and localization are ongoing areas for improvement.

## Report a barrier

Please open a [bug report](https://github.com/kiranjoyalwaye-cpu/personal-ai-os/issues/new/choose) and identify the accessibility feature or assistive technology, browser/OS, affected surface and steps that could reproduce the problem. Share only sanitized screenshots or synthetic examples; personal disability or medical information is not required. If possible, describe what would make the task usable for you.

Contributors should preserve keyboard access, text fallback, reduced motion, clear consent and visible focus. See the [contribution guide](CONTRIBUTING.md) and [roadmap](ROADMAP.md) for ways to help.

Last updated: 2026-12-31.
