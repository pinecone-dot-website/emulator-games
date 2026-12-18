---
name: 1000x-ur-game
description: Run an iterative game polish pass with matched gameplay captures, blind comparisons, and focused changes. Use when the user asks for the 1000x game workflow or a broad visual and gameplay quality review.
---

# Game polish through playtesting

Pick a repeatable gameplay sequence that exposes the issue. Record the build, controls, and camera position or game state needed to reproduce it. For console work, follow the platform skill for building and testing in an emulator.

1. Capture a baseline. Choose a concrete goal such as reading a corner at speed, distinguishing an enemy from the scenery, or reducing input delay.
2. Change one aspect at a time and replay the same sequence. Compare frames at the intended display size and check the result in motion.
3. Where possible, shuffle the captures and have a reviewer judge them without knowing which build is newer. Ask for specific evidence. Check controls, game state, and frame rate alongside visual quality.
4. Keep improvements that meet the goal. Repeat for the next priority within the requested scope, then show the before and after captures and report any trade-offs.

## Prompt references

- [Original game improvement prompt](references/orig.md) describes dividing a broad review into individual areas and comparing results.
- [First-person shooter example](references/cod.md) illustrates applying the review process to visuals and physics.
