#include <assert.h>
#include <stdio.h>
#include <linux/input-event-codes.h>

#include "../flash_gfn_gamepad_map.h"

int main(void)
{
    assert(flash_gfn_is_xpad(0x045e, 0x028e));
    assert(flash_gfn_is_xpad(0x045e, 0x0719));
    assert(!flash_gfn_is_xpad(0x054c, 0x0ce6));

    assert(flash_gfn_map_face_button(0x045e, 0x028e, BTN_SOUTH) == BTN_SOUTH);
    assert(flash_gfn_map_face_button(0x045e, 0x028e, BTN_EAST) == BTN_EAST);
    assert(flash_gfn_map_face_button(0x045e, 0x028e, BTN_NORTH) == BTN_WEST);
    assert(flash_gfn_map_face_button(0x045e, 0x028e, BTN_WEST) == BTN_NORTH);

    assert(flash_gfn_map_face_button(0x054c, 0x05c4, BTN_SOUTH) == BTN_SOUTH);
    assert(flash_gfn_map_face_button(0x054c, 0x05c4, BTN_EAST) == BTN_EAST);
    assert(flash_gfn_map_face_button(0x054c, 0x05c4, BTN_WEST) == BTN_WEST);
    assert(flash_gfn_map_face_button(0x054c, 0x05c4, BTN_NORTH) == BTN_NORTH);
    assert(flash_gfn_map_face_button(0x054c, 0x0ce6, BTN_WEST) == BTN_WEST);

    assert(flash_gfn_normalize_axis(0, 0, 1023) == -32768);
    assert(flash_gfn_normalize_axis(512, 0, 1023) == 0);
    assert(flash_gfn_normalize_axis(1023, 0, 1023) == 32767);
    assert(flash_gfn_normalize_axis(128, 0, 255) == 0);
    assert(flash_gfn_normalize_axis(0, 20, 20) == 0);

    assert(flash_gfn_normalize_trigger(0, 0, 255) == 0);
    assert(flash_gfn_normalize_trigger(127, 0, 255) >= 126);
    assert(flash_gfn_normalize_trigger(255, 0, 255) == 255);
    assert(flash_gfn_normalize_trigger(10, 10, 10) == 0);

    assert(flash_gfn_apply_deadzone(0, 1966) == 0);
    assert(flash_gfn_apply_deadzone(1000, 1966) == 0);
    assert(flash_gfn_apply_deadzone(-1000, 1966) == 0);
    assert(flash_gfn_apply_deadzone(32767, 1966) == 32767);
    assert(flash_gfn_apply_deadzone(-32768, 1966) == -32768);
    assert(flash_gfn_apply_deadzone(20000, 0) == 20000);

    puts("mapping tests: PASS");
    return 0;
}
