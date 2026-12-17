#pragma once
// fionn-custom: visual layer on top of the generated EEZ UI ("Espresso noir": warm black, ivory, champagne).
// Kept out of the generated files so upstream UI updates merge cleanly; DefaultUI only calls the hooks below.

#include <lvgl.h>

namespace fionn {

// Overwrites the EEZ theme palette. Call before ui_init(), so every screen is created with it.
void applyPalette();

// Refines styles the palette cannot reach (meter tick weight). Idempotent; call after the screens exist and
// whenever another screen becomes active (screens created on demand).
void refine(lv_obj_t *root);

// refine() for every screen created so far.
void refineAll();

// refine() for the active screen, only when it changed since the last call. Cheap enough for the UI loop.
void refineActiveScreen();

} // namespace fionn
