// Browser build (sim/wasm): no socket server, so no embedded WebUI. Satisfies the blob symbols the
// WebUI plugin references (C++ linkage, as declared in the generated web_ui_manifest.h).
#include <cstdint>

extern const uint8_t gWebUiBlobStart[] = {0};
extern const uint8_t gWebUiBlobEnd[] = {0};
