# Wacky Cart model tool

Open [kart.html](kart.html) in a browser to preview the kart and all four drivers,
adjust the sprite camera elevation, and save a sprite sheet. The default elevation
is **10°**. Three.js loads from a CDN.

Both games use this shared geometry, with platform-specific exporters:

```sh
make -C nes/wacky-cart sprites      # NES three-colour sprites
make -C genesis/wacky-cart sprites  # Shaded Genesis palettes and portraits
```

Exporters require Google Chrome and save assets in each game's `art/` directory.
Normal ROM builds use those saved assets without opening the model tool.
