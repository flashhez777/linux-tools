/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef FLASH_GFN_GAMEPAD_MAP_H
#define FLASH_GFN_GAMEPAD_MAP_H

#ifdef __KERNEL__
#include <linux/types.h>
#include <linux/input-event-codes.h>
typedef s32 flash_gfn_s32;
typedef s64 flash_gfn_s64;
typedef u16 flash_gfn_u16;
typedef u32 flash_gfn_u32;
#else
#include <stdint.h>
#include <linux/input-event-codes.h>
typedef int32_t flash_gfn_s32;
typedef int64_t flash_gfn_s64;
typedef uint16_t flash_gfn_u16;
typedef uint32_t flash_gfn_u32;
#endif

static inline int flash_gfn_is_xpad(flash_gfn_u16 vendor,
                                    flash_gfn_u16 product)
{
    return vendor == 0x045e &&
           (product == 0x028e || product == 0x0719 || product == 0x02a1);
}

/*
 * xpad reports the legacy Xbox BTN_X/BTN_Y aliases. Those numeric codes are
 * BTN_NORTH/BTN_WEST, but the physical Xbox positions are left/top. Convert
 * only the known xpad IDs; Sony's BTN_WEST (Square) and BTN_NORTH (Triangle)
 * already use the canonical spatial Linux positions.
 */
static inline flash_gfn_u16
flash_gfn_map_face_button(flash_gfn_u16 vendor, flash_gfn_u16 product,
                          flash_gfn_u16 code)
{
    if (!flash_gfn_is_xpad(vendor, product))
        return code;

    if (code == BTN_NORTH)
        return BTN_WEST;
    if (code == BTN_WEST)
        return BTN_NORTH;
    return code;
}

static inline flash_gfn_s32
flash_gfn_normalize_axis(flash_gfn_s32 value,
                         flash_gfn_s32 minimum,
                         flash_gfn_s32 maximum)
{
    flash_gfn_s64 center;
    flash_gfn_s64 scaled;

    if (maximum <= minimum)
        return 0;

    if (value < minimum)
        value = minimum;
    else if (value > maximum)
        value = maximum;

    center = (flash_gfn_s64)minimum +
             (((flash_gfn_s64)maximum - minimum + 1) / 2);

    if (value >= center) {
        flash_gfn_s64 span = (flash_gfn_s64)maximum - center;
        if (!span)
            return 0;
        scaled = ((flash_gfn_s64)value - center) * 32767;
        scaled = (scaled + span / 2) / span;
    } else {
        flash_gfn_s64 span = center - minimum;
        if (!span)
            return 0;
        scaled = ((flash_gfn_s64)value - center) * 32768;
        scaled = (scaled - span / 2) / span;
    }

    if (scaled < -32768)
        scaled = -32768;
    if (scaled > 32767)
        scaled = 32767;
    return (flash_gfn_s32)scaled;
}

static inline flash_gfn_s32
flash_gfn_normalize_trigger(flash_gfn_s32 value,
                            flash_gfn_s32 minimum,
                            flash_gfn_s32 maximum)
{
    flash_gfn_s64 scaled;

    if (maximum <= minimum)
        return 0;

    if (value < minimum)
        value = minimum;
    else if (value > maximum)
        value = maximum;

    scaled = ((flash_gfn_s64)value - minimum) * 255;
    scaled = (scaled + ((flash_gfn_s64)maximum - minimum) / 2) /
             ((flash_gfn_s64)maximum - minimum);
    if (scaled < 0)
        scaled = 0;
    if (scaled > 255)
        scaled = 255;
    return (flash_gfn_s32)scaled;
}

/* Deadzone and values use signed 16-bit XInput-style units. */
static inline flash_gfn_s32
flash_gfn_apply_deadzone(flash_gfn_s32 value, flash_gfn_u32 deadzone)
{
    flash_gfn_s64 magnitude;
    flash_gfn_s64 denominator;
    flash_gfn_s64 adjusted;
    flash_gfn_s64 limit;

    if (!value)
        return 0;
    if (deadzone > 8192)
        deadzone = 8192;

    magnitude = value < 0 ? -(flash_gfn_s64)value : value;
    if (magnitude <= deadzone)
        return 0;

    limit = value < 0 ? 32768 : 32767;
    denominator = limit - deadzone;
    if (denominator <= 0)
        return 0;

    adjusted = (magnitude - deadzone) * limit;
    adjusted = (adjusted + denominator / 2) / denominator;
    if (adjusted > limit)
        adjusted = limit;
    return value < 0 ? (flash_gfn_s32)-adjusted : (flash_gfn_s32)adjusted;
}

#endif
