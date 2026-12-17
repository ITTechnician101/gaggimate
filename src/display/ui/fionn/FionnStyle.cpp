#include "FionnStyle.h"

#include <display/ui/default/eez/screens.h>

namespace fionn {

namespace {

// Slot order as in enum Colors (eez/screens.h):
// text, background, accent (progress), secondary text, heating, ticks, temperature, pressure, warning,
// card, card border.
constexpr uint32_t DARK[11] = {
    0xffece5da, // ivory
    0xff0e0c0a, // warm black
    0xffc9a66b, // champagne
    0xff8a8278, // taupe
    0xff7c6a55, // bronze
    0xff36302a, // ticks, recede until active
    0xffd4835e, // terracotta
    0xff93b4c6, // steel blue
    0xffe3b25a, // amber
    0xff181410, // card
    0xff2a241e, // card border
};

constexpr uint32_t LIGHT[11] = {
    0xff1c1713, 0xfff6f1ea, 0xff9c7a43, 0xff8a8073, 0xffa58d6f, 0xffdcd3c7,
    0xffb8603a, 0xff4f7a93, 0xffc58a1f, 0xffefe8de, 0xffe2d8cb,
};

// Panel-friendly black variant: true black background (AMOLED), same accents.
constexpr uint32_t AMOLED[11] = {
    0xffece5da, 0xff000000, 0xffc9a66b, 0xff8a8278, 0xff7c6a55, 0xff332d27,
    0xffd4835e, 0xff93b4c6, 0xffe3b25a, 0xff000000, 0xff000000,
};

constexpr uint16_t TICK_WIDTH = 4; // stock: 10

lv_obj_t *lastScreen = nullptr;

void copy(uint32_t (&dst)[11], const uint32_t (&src)[11]) {
    for (int i = 0; i < 11; i++)
        dst[i] = src[i];
}

void refineMeter(lv_obj_t *obj) {
    auto *meter = reinterpret_cast<lv_meter_t *>(obj);
    for (auto *scale = static_cast<lv_meter_scale_t *>(_lv_ll_get_head(&meter->scale_ll)); scale != nullptr;
         scale = static_cast<lv_meter_scale_t *>(_lv_ll_get_next(&meter->scale_ll, scale))) {
        if (scale->tick_width != TICK_WIDTH && scale->tick_cnt > 0) {
            scale->tick_width = TICK_WIDTH;
            lv_obj_invalidate(obj);
        }
    }
}

} // namespace

void applyPalette() {
    copy(theme_colors[THEME_ID_DARK], DARK);
    copy(theme_colors[THEME_ID_LIGHT], LIGHT);
    copy(theme_colors[THEME_ID_AMOLED_DARK], AMOLED);
}

void refine(lv_obj_t *root) {
    if (root == nullptr)
        return;
    if (lv_obj_check_type(root, &lv_meter_class))
        refineMeter(root);
    const uint32_t count = lv_obj_get_child_cnt(root);
    for (uint32_t i = 0; i < count; i++)
        refine(lv_obj_get_child(root, i));
}

void refineAll() {
    // The first members of `objects` are the screens, in ScreensEnum order.
    auto **screens = reinterpret_cast<lv_obj_t **>(&objects);
    for (int i = 0; i < _SCREEN_ID_LAST; i++)
        refine(screens[i]);
}

void refineActiveScreen() {
    lv_obj_t *screen = lv_scr_act();
    if (screen == lastScreen)
        return;
    lastScreen = screen;
    refine(screen);
}

} // namespace fionn
