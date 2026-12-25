// SPDX-License-Identifier: GPL-2.0-only
/*
 * FLASH GeForce NOW gamepad input normalizer.
 *
 * This is an input-core translation handler, not a USB/HID transport driver.
 * It attaches to a recognized physical gamepad, exclusively grabs its input
 * handle, and registers a canonical Xbox-360-compatible input device for
 * browsers and games. It does not implement Valve's proprietary Steam Client
 * action-set engine; it exposes kernel-level per-controller mapping controls.
 */
#include <linux/bitops.h>
#include <linux/errno.h>
#include <linux/input.h>
#include <linux/device.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/math64.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/sysfs.h>

#include "flash_gfn_gamepad_map.h"

#define FLASH_GFN_VERSION "1.0.0"
#define FLASH_GFN_GAMEPAD_PHYS "flash-gfn-gamepad"
#define FLASH_GFN_GAMEPAD_NAME "FLASH Steam Input Compatible Xbox 360 Gamepad"
#define XBOX360_VENDOR 0x045e
#define XBOX360_PRODUCT 0x028e

#define FLASH_GFN_DEFAULT_DEADZONE 1966U
#define FLASH_GFN_MAX_DEADZONE 8192U
#define FLASH_GFN_MAP_NONE 0U
#define FLASH_GFN_AXIS_INVERT_X BIT(0)
#define FLASH_GFN_AXIS_INVERT_Y BIT(1)
#define FLASH_GFN_AXIS_INVERT_RX BIT(2)
#define FLASH_GFN_AXIS_INVERT_RY BIT(3)

static bool exclusive_grab = true;
module_param(exclusive_grab, bool, 0444);
MODULE_PARM_DESC(exclusive_grab,
                 "Grab physical gamepad input exclusively to prevent duplicate controls (default: true)");

static unsigned int default_deadzone = FLASH_GFN_DEFAULT_DEADZONE;
module_param(default_deadzone, uint, 0444);
MODULE_PARM_DESC(default_deadzone,
                 "Default signed-stick deadzone in normalized 0..32767 units (0..8192)");

struct flash_gfn_pad {
    struct input_handle handle;
    struct input_dev *virtual_dev;
    char phys[128];
    const char *profile;
    u16 vendor;
    u16 product;
    bool xpad_compat;
    u64 profile_id;
    unsigned int deadzone;
    unsigned int invert_axes;
    u16 button_map[KEY_CNT];
    u16 auto_button_map[KEY_CNT];
    int hat_x;
    int hat_y;
    bool z_pair_is_right_stick;
    bool handle_registered;
    bool source_opened;
    bool source_grabbed;
    bool virtual_registered;
};

static struct input_handler flash_gfn_handler;

static bool flash_gfn_is_valid_output_button(unsigned int code)
{
    if (code >= BTN_TRIGGER_HAPPY1 && code <= BTN_TRIGGER_HAPPY40)
        return true;

    switch (code) {
    case BTN_SOUTH:
    case BTN_EAST:
    case BTN_WEST:
    case BTN_NORTH:
    case BTN_TL:
    case BTN_TR:
    case BTN_TL2:
    case BTN_TR2:
    case BTN_SELECT:
    case BTN_START:
    case BTN_MODE:
    case BTN_THUMBL:
    case BTN_THUMBR:
    case BTN_DPAD_UP:
    case BTN_DPAD_DOWN:
    case BTN_DPAD_LEFT:
    case BTN_DPAD_RIGHT:
        return true;
    default:
        return false;
    }
}

static bool flash_gfn_is_source_button(unsigned int code)
{
    return flash_gfn_is_valid_output_button(code) ||
           (code >= BTN_MISC && code <= BTN_GEAR_DOWN);
}


static bool flash_gfn_is_source_gamepad(struct input_dev *dev)
{
    bool has_face_button;
    bool has_stick_pair;

    if (!dev || !test_bit(EV_KEY, dev->evbit) ||
        !test_bit(EV_ABS, dev->evbit))
        return false;

    if (dev->phys && !strncmp(dev->phys, FLASH_GFN_GAMEPAD_PHYS,
                              strlen(FLASH_GFN_GAMEPAD_PHYS)))
        return false;

    /* Steam's own virtual pad is already normalized; never wrap it again. */
    if (dev->id.vendor == 0x28de && dev->id.product == 0x11ff)
        return false;

    has_face_button = test_bit(BTN_SOUTH, dev->keybit) ||
                      test_bit(BTN_A, dev->keybit) ||
                      test_bit(BTN_JOYSTICK, dev->keybit);
    has_stick_pair = test_bit(ABS_X, dev->absbit) &&
                     test_bit(ABS_Y, dev->absbit);

    return has_face_button && has_stick_pair;
}

static bool flash_gfn_source_uses_xpad(struct input_dev *source)
{
    struct device *device;

    if (flash_gfn_is_xpad(source->id.vendor, source->id.product))
        return true;

    for (device = source->dev.parent; device; device = device->parent) {
        if (device->driver && !strcmp(device->driver->name, "xpad"))
            return true;
    }

    return source->name && strnstr(source->name, "Xbox 360", 64);
}

static u64 flash_gfn_hash_identity(struct input_dev *source)
{
    const u64 offset_basis = 14695981039346656037ULL;
    const u64 prime = 1099511628211ULL;
    const char *identity;
    const u8 *bytes;
    u64 hash = offset_basis;
    u16 ids[3] = {
        source->id.bustype,
        source->id.vendor,
        source->id.product,
    };
    size_t index;

    /* Hash IDs plus HID unique serial when present; never expose the serial. */
    bytes = (const u8 *)ids;
    for (index = 0; index < sizeof(ids); index++) {
        hash ^= bytes[index];
        hash *= prime;
    }

    identity = source->uniq && *source->uniq ? source->uniq :
               source->phys && *source->phys ? source->phys :
               source->name ? source->name : "unknown-controller";
    for (index = 0; identity[index]; index++) {
        hash ^= (u8)identity[index];
        hash *= prime;
    }

    return hash ? hash : 1;
}

static const char *flash_gfn_detect_profile(struct input_dev *source)
{
    if (source->id.vendor == 0x054c) {
        switch (source->id.product) {
        case 0x05c4:
        case 0x09cc:
            return "dualshock4";
        case 0x0ce6:
            return "dualsense";
        case 0x0df2:
            return "dualsense-edge";
        default:
            break;
        }
    }

    if (flash_gfn_source_uses_xpad(source))
        return "xbox360-xpad";

    if (strnstr(source->name ? source->name : "", "Xbox", 64) ||
        strnstr(source->name ? source->name : "", "X-Box", 64))
        return "xbox-compatible";

    return "generic-gamepad";
}

static bool flash_gfn_axis_exists(struct input_dev *dev, unsigned int code)
{
    return code < ABS_CNT && test_bit(code, dev->absbit) && dev->absinfo;
}

static bool flash_gfn_axis_is_centered(struct input_dev *dev,
                                       unsigned int code)
{
    s64 minimum;
    s64 maximum;
    s64 center;
    s64 span;
    s64 center_magnitude;

    if (!flash_gfn_axis_exists(dev, code))
        return false;

    minimum = dev->absinfo[code].minimum;
    maximum = dev->absinfo[code].maximum;
    if (maximum <= minimum || minimum >= 0 || maximum <= 0)
        return false;

    center = minimum + ((maximum - minimum + 1) / 2);
    span = maximum - minimum;
    center_magnitude = center < 0 ? -center : center;
    return center_magnitude <= div_s64(span, 10);
}

static bool flash_gfn_z_pair_is_stick(struct input_dev *source)
{
    if (flash_gfn_axis_exists(source, ABS_RX) ||
        flash_gfn_axis_exists(source, ABS_RY))
        return false;

    return flash_gfn_axis_is_centered(source, ABS_Z) &&
           flash_gfn_axis_is_centered(source, ABS_RZ);
}

static void flash_gfn_report_hat(struct flash_gfn_pad *pad)
{
    input_report_key(pad->virtual_dev, BTN_DPAD_LEFT, pad->hat_x < 0);
    input_report_key(pad->virtual_dev, BTN_DPAD_RIGHT, pad->hat_x > 0);
    input_report_key(pad->virtual_dev, BTN_DPAD_UP, pad->hat_y < 0);
    input_report_key(pad->virtual_dev, BTN_DPAD_DOWN, pad->hat_y > 0);
}

static bool flash_gfn_button_target_is_used(struct flash_gfn_pad *pad,
                                            unsigned int target,
                                            unsigned int source_code)
{
    struct input_dev *source = pad->handle.dev;
    unsigned int code;

    for (code = 0; code < KEY_CNT; code++) {
        if (code == source_code)
            continue;
        if (READ_ONCE(pad->button_map[code]) == target ||
            READ_ONCE(pad->auto_button_map[code]) == target)
            return true;
        if (test_bit(code, source->keybit) &&
            flash_gfn_is_valid_output_button(code) && code == target)
            return true;
    }

    return false;
}


static unsigned int flash_gfn_map_button(struct flash_gfn_pad *pad,
                                         unsigned int source_code)
{
    unsigned int target;

    if (source_code >= KEY_CNT)
        return KEY_MAX;

    target = READ_ONCE(pad->button_map[source_code]);
    if (target != FLASH_GFN_MAP_NONE)
        return target;

    if (source_code == BTN_SOUTH || source_code == BTN_EAST ||
        source_code == BTN_WEST || source_code == BTN_NORTH) {
        if (pad->xpad_compat) {
            if (source_code == BTN_NORTH)
                return BTN_WEST;
            if (source_code == BTN_WEST)
                return BTN_NORTH;
        }
    }

    if (flash_gfn_is_valid_output_button(source_code))
        return source_code;
    if (!flash_gfn_is_source_button(source_code))
        return KEY_MAX;

    target = READ_ONCE(pad->auto_button_map[source_code]);
    if (target != FLASH_GFN_MAP_NONE)
        return target;

    for (target = BTN_TRIGGER_HAPPY1; target <= BTN_TRIGGER_HAPPY40; target++) {
        if (flash_gfn_button_target_is_used(pad, target, source_code))
            continue;
        WRITE_ONCE(pad->auto_button_map[source_code], target);
        return target;
    }

    return KEY_MAX;
}

static void flash_gfn_handle_key(struct flash_gfn_pad *pad,
                                 unsigned int code, int value)
{
    unsigned int target;

    if (code >= KEY_CNT || !flash_gfn_is_source_button(code))
        return;

    target = flash_gfn_map_button(pad, code);
    if (!flash_gfn_is_valid_output_button(target))
        return;

    input_report_key(pad->virtual_dev, target, !!value);
}

static void flash_gfn_report_stick_axis(struct flash_gfn_pad *pad,
                                        unsigned int source_code,
                                        unsigned int target_code,
                                        unsigned int invert_mask,
                                        int value)
{
    struct input_dev *source = pad->handle.dev;
    int minimum = source->absinfo[source_code].minimum;
    int maximum = source->absinfo[source_code].maximum;
    int normalized;
    unsigned int invert = READ_ONCE(pad->invert_axes);

    normalized = flash_gfn_normalize_axis(value, minimum, maximum);
    normalized = flash_gfn_apply_deadzone(normalized,
                                          READ_ONCE(pad->deadzone));
    if (invert & invert_mask) {
        normalized = -normalized;
        normalized = clamp(normalized, -32768, 32767);
    }

    input_report_abs(pad->virtual_dev, target_code, normalized);
}

static void flash_gfn_report_trigger(struct flash_gfn_pad *pad,
                                     unsigned int source_code,
                                     unsigned int target_code,
                                     int value)
{
    struct input_dev *source = pad->handle.dev;
    int minimum = source->absinfo[source_code].minimum;
    int maximum = source->absinfo[source_code].maximum;

    input_report_abs(pad->virtual_dev, target_code,
                     flash_gfn_normalize_trigger(value, minimum, maximum));
}

static void flash_gfn_handle_abs(struct flash_gfn_pad *pad,
                                 unsigned int code, int value)
{
    struct input_dev *source = pad->handle.dev;

    if (!flash_gfn_axis_exists(source, code))
        return;

    switch (code) {
    case ABS_X:
        flash_gfn_report_stick_axis(pad, code, ABS_X,
                                    FLASH_GFN_AXIS_INVERT_X, value);
        break;
    case ABS_Y:
        flash_gfn_report_stick_axis(pad, code, ABS_Y,
                                    FLASH_GFN_AXIS_INVERT_Y, value);
        break;
    case ABS_RX:
        flash_gfn_report_stick_axis(pad, code, ABS_RX,
                                    FLASH_GFN_AXIS_INVERT_RX, value);
        break;
    case ABS_RY:
        flash_gfn_report_stick_axis(pad, code, ABS_RY,
                                    FLASH_GFN_AXIS_INVERT_RY, value);
        break;
    case ABS_Z:
        if (pad->z_pair_is_right_stick)
            flash_gfn_report_stick_axis(pad, code, ABS_RX,
                                        FLASH_GFN_AXIS_INVERT_RX, value);
        else
            flash_gfn_report_trigger(pad, code, ABS_Z, value);
        break;
    case ABS_RZ:
        if (pad->z_pair_is_right_stick)
            flash_gfn_report_stick_axis(pad, code, ABS_RY,
                                        FLASH_GFN_AXIS_INVERT_RY, value);
        else
            flash_gfn_report_trigger(pad, code, ABS_RZ, value);
        break;
    case ABS_BRAKE:
    case ABS_THROTTLE:
        flash_gfn_report_trigger(pad, code, ABS_Z, value);
        break;
    case ABS_GAS:
        flash_gfn_report_trigger(pad, code, ABS_RZ, value);
        break;
    case ABS_HAT0X:
        pad->hat_x = value < 0 ? -1 : value > 0 ? 1 : 0;
        input_report_abs(pad->virtual_dev, ABS_HAT0X, pad->hat_x);
        flash_gfn_report_hat(pad);
        break;
    case ABS_HAT0Y:
        pad->hat_y = value < 0 ? -1 : value > 0 ? 1 : 0;
        input_report_abs(pad->virtual_dev, ABS_HAT0Y, pad->hat_y);
        flash_gfn_report_hat(pad);
        break;
    default:
        break;
    }
}

static void flash_gfn_event(struct input_handle *handle, unsigned int type,
                            unsigned int code, int value)
{
    struct flash_gfn_pad *pad = handle->private;

    if (!pad || !READ_ONCE(pad->virtual_dev))
        return;

    switch (type) {
    case EV_KEY:
        flash_gfn_handle_key(pad, code, value);
        break;
    case EV_ABS:
        flash_gfn_handle_abs(pad, code, value);
        break;
    case EV_SYN:
        if (code == SYN_REPORT)
            input_sync(pad->virtual_dev);
        break;
    default:
        break;
    }
}

static ssize_t profile_show(struct device *device,
                            struct device_attribute *attribute, char *buffer)
{
    struct input_dev *input = to_input_dev(device);
    struct flash_gfn_pad *pad = input_get_drvdata(input);

    (void)attribute;
    return sysfs_emit(buffer, "%s\n", pad ? pad->profile : "unknown");
}
static DEVICE_ATTR_RO(profile);

static ssize_t profile_id_show(struct device *device,
                                struct device_attribute *attribute,
                                char *buffer)
{
    struct input_dev *input = to_input_dev(device);
    struct flash_gfn_pad *pad = input_get_drvdata(input);

    (void)attribute;
    return sysfs_emit(buffer, "%016llx\\n",
                      pad ? (unsigned long long)pad->profile_id : 0ULL);
}
static DEVICE_ATTR_RO(profile_id);

static ssize_t deadzone_show(struct device *device,
                             struct device_attribute *attribute, char *buffer)
{
    struct input_dev *input = to_input_dev(device);
    struct flash_gfn_pad *pad = input_get_drvdata(input);

    (void)attribute;
    return sysfs_emit(buffer, "%u\n", pad ? READ_ONCE(pad->deadzone) : 0);
}

static ssize_t deadzone_store(struct device *device,
                              struct device_attribute *attribute,
                              const char *buffer, size_t count)
{
    struct input_dev *input = to_input_dev(device);
    struct flash_gfn_pad *pad = input_get_drvdata(input);
    unsigned int value;
    int error;

    (void)attribute;
    if (!pad)
        return -ENODEV;

    error = kstrtouint(buffer, 0, &value);
    if (error)
        return error;
    if (value > FLASH_GFN_MAX_DEADZONE)
        return -ERANGE;

    WRITE_ONCE(pad->deadzone, value);
    return count;
}
static DEVICE_ATTR_RW(deadzone);

static ssize_t invert_axes_show(struct device *device,
                                struct device_attribute *attribute,
                                char *buffer)
{
    struct input_dev *input = to_input_dev(device);
    struct flash_gfn_pad *pad = input_get_drvdata(input);

    (void)attribute;
    return sysfs_emit(buffer, "0x%x\n",
                      pad ? READ_ONCE(pad->invert_axes) : 0);
}

static ssize_t invert_axes_store(struct device *device,
                                 struct device_attribute *attribute,
                                 const char *buffer, size_t count)
{
    struct input_dev *input = to_input_dev(device);
    struct flash_gfn_pad *pad = input_get_drvdata(input);
    unsigned int value;
    int error;

    (void)attribute;
    if (!pad)
        return -ENODEV;

    error = kstrtouint(buffer, 0, &value);
    if (error)
        return error;
    if (value & ~(FLASH_GFN_AXIS_INVERT_X | FLASH_GFN_AXIS_INVERT_Y |
                  FLASH_GFN_AXIS_INVERT_RX | FLASH_GFN_AXIS_INVERT_RY))
        return -ERANGE;

    WRITE_ONCE(pad->invert_axes, value);
    return count;
}
static DEVICE_ATTR_RW(invert_axes);

static ssize_t button_map_show(struct device *device,
                               struct device_attribute *attribute,
                               char *buffer)
{
    struct input_dev *input = to_input_dev(device);
    struct flash_gfn_pad *pad = input_get_drvdata(input);
    ssize_t offset = 0;
    unsigned int code;

    (void)attribute;
    if (!pad)
        return -ENODEV;

    for (code = 0; code < KEY_CNT; code++) {
        unsigned int target = READ_ONCE(pad->button_map[code]);
        if (target == FLASH_GFN_MAP_NONE)
            continue;
        offset += sysfs_emit_at(buffer, offset, "%s%u:%u",
                                offset ? " " : "", code, target);
        if (offset >= PAGE_SIZE - 1)
            break;
    }
    if (!offset)
        offset = sysfs_emit(buffer, "default\n");
    else
        offset += sysfs_emit_at(buffer, offset, "\n");

    return offset;
}

static ssize_t button_map_store(struct device *device,
                                struct device_attribute *attribute,
                                const char *buffer, size_t count)
{
    struct input_dev *input = to_input_dev(device);
    struct flash_gfn_pad *pad = input_get_drvdata(input);
    char *copy;
    char *cursor;
    char *token;
    u16 *new_map;
    unsigned int source;
    unsigned int target;
    unsigned int index;
    int error = 0;

    (void)attribute;
    if (!pad)
        return -ENODEV;

    new_map = kmalloc_array(KEY_CNT, sizeof(*new_map), GFP_KERNEL);
    if (!new_map)
        return -ENOMEM;
    memset(new_map, 0, KEY_CNT * sizeof(*new_map));

    copy = kstrndup(buffer, count, GFP_KERNEL);
    if (!copy) {
        kfree(new_map);
        return -ENOMEM;
    }

    cursor = strim(copy);
    if (strcmp(cursor, "default") != 0) {
        while ((token = strsep(&cursor, ", \n\t")) != NULL) {
            char trailing;
            if (!*token)
                continue;
            if (sscanf(token, "%u:%u%c", &source, &target, &trailing) != 2 ||
                source >= KEY_CNT || target >= KEY_CNT ||
                !test_bit(source, pad->handle.dev->keybit) ||
                !flash_gfn_is_valid_output_button(target)) {
                error = -EINVAL;
                break;
            }
            new_map[source] = target;
        }
    }

    if (!error) {
        for (index = 0; index < KEY_CNT; index++)
            WRITE_ONCE(pad->button_map[index], new_map[index]);
    }

    kfree(copy);
    kfree(new_map);
    return error ? error : count;
}
static DEVICE_ATTR_RW(button_map);

static struct attribute *flash_gfn_pad_attributes[] = {
    &dev_attr_profile.attr,
    &dev_attr_profile_id.attr,
    &dev_attr_deadzone.attr,
    &dev_attr_invert_axes.attr,
    &dev_attr_button_map.attr,
    NULL,
};

static const struct attribute_group flash_gfn_pad_attribute_group = {
    .name = "flash_gfn",
    .attrs = flash_gfn_pad_attributes,
};

static const struct attribute_group *flash_gfn_pad_groups[] = {
    &flash_gfn_pad_attribute_group,
    NULL,
};

static void flash_gfn_configure_virtual_device(struct flash_gfn_pad *pad,
                                                struct input_dev *source)
{
    struct input_dev *virtual_dev = pad->virtual_dev;
    unsigned int code;

    virtual_dev->name = FLASH_GFN_GAMEPAD_NAME;
    virtual_dev->phys = pad->phys;
    virtual_dev->id.bustype = BUS_USB;
    virtual_dev->id.vendor = XBOX360_VENDOR;
    virtual_dev->id.product = XBOX360_PRODUCT;
    virtual_dev->id.version = 0x0100;
    virtual_dev->dev.parent = &source->dev;
    virtual_dev->dev.groups = flash_gfn_pad_groups;

    input_set_capability(virtual_dev, EV_KEY, BTN_SOUTH);
    input_set_capability(virtual_dev, EV_KEY, BTN_EAST);
    input_set_capability(virtual_dev, EV_KEY, BTN_WEST);
    input_set_capability(virtual_dev, EV_KEY, BTN_NORTH);
    input_set_capability(virtual_dev, EV_KEY, BTN_TL);
    input_set_capability(virtual_dev, EV_KEY, BTN_TR);
    input_set_capability(virtual_dev, EV_KEY, BTN_TL2);
    input_set_capability(virtual_dev, EV_KEY, BTN_TR2);
    input_set_capability(virtual_dev, EV_KEY, BTN_SELECT);
    input_set_capability(virtual_dev, EV_KEY, BTN_START);
    input_set_capability(virtual_dev, EV_KEY, BTN_MODE);
    input_set_capability(virtual_dev, EV_KEY, BTN_THUMBL);
    input_set_capability(virtual_dev, EV_KEY, BTN_THUMBR);
    input_set_capability(virtual_dev, EV_KEY, BTN_DPAD_UP);
    input_set_capability(virtual_dev, EV_KEY, BTN_DPAD_DOWN);
    input_set_capability(virtual_dev, EV_KEY, BTN_DPAD_LEFT);
    input_set_capability(virtual_dev, EV_KEY, BTN_DPAD_RIGHT);
    for (code = BTN_TRIGGER_HAPPY1; code <= BTN_TRIGGER_HAPPY40; code++)
        input_set_capability(virtual_dev, EV_KEY, code);

    input_set_abs_params(virtual_dev, ABS_X, -32768, 32767, 16, 128);
    input_set_abs_params(virtual_dev, ABS_Y, -32768, 32767, 16, 128);
    input_set_abs_params(virtual_dev, ABS_RX, -32768, 32767, 16, 128);
    input_set_abs_params(virtual_dev, ABS_RY, -32768, 32767, 16, 128);
    input_set_abs_params(virtual_dev, ABS_Z, 0, 255, 0, 0);
    input_set_abs_params(virtual_dev, ABS_RZ, 0, 255, 0, 0);
    input_set_abs_params(virtual_dev, ABS_HAT0X, -1, 1, 0, 0);
    input_set_abs_params(virtual_dev, ABS_HAT0Y, -1, 1, 0, 0);
    input_set_drvdata(virtual_dev, pad);
}

static void flash_gfn_sync_initial_state(struct flash_gfn_pad *pad)
{
    struct input_dev *source = pad->handle.dev;
    unsigned int code;

    /* Mirror controls that were already held when the kernel handler attached. */
    for (code = 0; code < KEY_CNT; code++) {
        if (test_bit(code, source->key) && flash_gfn_is_source_button(code))
            flash_gfn_handle_key(pad, code, 1);
    }

    for (code = 0; code < ABS_CNT; code++) {
        if (flash_gfn_axis_exists(source, code))
            flash_gfn_handle_abs(pad, code, source->absinfo[code].value);
    }

    input_sync(pad->virtual_dev);
}

static void flash_gfn_cleanup_pad(struct flash_gfn_pad *pad)
{
    if (!pad)
        return;

    if (pad->source_grabbed) {
        input_release_device(&pad->handle);
        pad->source_grabbed = false;
    }
    if (pad->source_opened) {
        input_close_device(&pad->handle);
        pad->source_opened = false;
    }
    if (pad->handle_registered) {
        input_unregister_handle(&pad->handle);
        pad->handle_registered = false;
    }
    if (pad->virtual_registered && pad->virtual_dev) {
        input_unregister_device(pad->virtual_dev);
        pad->virtual_dev = NULL;
        pad->virtual_registered = false;
    } else if (pad->virtual_dev) {
        input_free_device(pad->virtual_dev);
        pad->virtual_dev = NULL;
    }
    kfree(pad);
}

static int flash_gfn_connect(struct input_handler *handler,
                             struct input_dev *source,
                             const struct input_device_id *id)
{
    struct flash_gfn_pad *pad;
    struct input_dev *virtual_dev;
    int error;
    unsigned int index;

    (void)handler;
    (void)id;

    if (!flash_gfn_is_source_gamepad(source))
        return -ENODEV;

    pad = kzalloc(sizeof(*pad), GFP_KERNEL);
    if (!pad)
        return -ENOMEM;

    pad->vendor = source->id.vendor;
    pad->product = source->id.product;
    pad->profile_id = flash_gfn_hash_identity(source);
    pad->profile = flash_gfn_detect_profile(source);
    pad->xpad_compat = flash_gfn_source_uses_xpad(source);
    pad->deadzone = min(default_deadzone, FLASH_GFN_MAX_DEADZONE);
    pad->z_pair_is_right_stick = flash_gfn_z_pair_is_stick(source);
    pad->profile_id = flash_gfn_hash_identity(source);
    for (index = 0; index < KEY_CNT; index++) {
        pad->button_map[index] = FLASH_GFN_MAP_NONE;
        pad->auto_button_map[index] = FLASH_GFN_MAP_NONE;
    }

    /*
     * Pre-allocate extension slots in ascending Linux key-code order. This
     * keeps extra physical buttons stable across presses and reconnects.
     */
    for (index = 0; index < KEY_CNT; index++) {
        if (test_bit(index, source->keybit) &&
            flash_gfn_is_source_button(index) &&
            !flash_gfn_is_valid_output_button(index))
            (void)flash_gfn_map_button(pad, index);
    }

    pad->handle.dev = source;
    pad->handle.handler = &flash_gfn_handler;
    pad->handle.name = "flash-gfn-gamepad";
    pad->handle.private = pad;

    snprintf(pad->phys, sizeof(pad->phys), "%s/%s",
             FLASH_GFN_GAMEPAD_PHYS,
             source->phys && *source->phys ? source->phys :
             dev_name(&source->dev));

    virtual_dev = input_allocate_device();
    if (!virtual_dev) {
        kfree(pad);
        return -ENOMEM;
    }
    pad->virtual_dev = virtual_dev;
    flash_gfn_configure_virtual_device(pad, source);

    error = input_register_device(virtual_dev);
    if (error) {
        input_free_device(virtual_dev);
        pad->virtual_dev = NULL;
        kfree(pad);
        return error;
    }
    pad->virtual_registered = true;

    error = input_register_handle(&pad->handle);
    if (error) {
        flash_gfn_cleanup_pad(pad);
        return error;
    }
    pad->handle_registered = true;

    error = input_open_device(&pad->handle);
    if (error) {
        flash_gfn_cleanup_pad(pad);
        return error;
    }
    pad->source_opened = true;

    if (exclusive_grab) {
        error = input_grab_device(&pad->handle);
        if (error) {
            flash_gfn_cleanup_pad(pad);
            return error;
        }
        pad->source_grabbed = true;
    }

    flash_gfn_sync_initial_state(pad);

    dev_info(&source->dev,
             "FLASH gamepad profile=%s, virtual=%04x:%04x, deadzone=%u, exclusive=%s\n",
             pad->profile, XBOX360_VENDOR, XBOX360_PRODUCT, pad->deadzone,
             exclusive_grab ? "yes" : "no");
    return 0;
}

static void flash_gfn_disconnect(struct input_handle *handle)
{
    struct flash_gfn_pad *pad = handle->private;

    flash_gfn_cleanup_pad(pad);
}

static bool flash_gfn_match(struct input_handler *handler,
                            struct input_dev *dev)
{
    (void)handler;
    return flash_gfn_is_source_gamepad(dev);
}

static const struct input_device_id flash_gfn_ids[] = {
    {
        .flags = INPUT_DEVICE_ID_MATCH_EVBIT,
        .evbit = { BIT_MASK(EV_KEY) | BIT_MASK(EV_ABS) },
    },
    { },
};

static struct input_handler flash_gfn_handler = {
    .event = flash_gfn_event,
    .match = flash_gfn_match,
    .connect = flash_gfn_connect,
    .disconnect = flash_gfn_disconnect,
    .name = "flash_gfn_gamepad",
    .id_table = flash_gfn_ids,
};

static int __init flash_gfn_init(void)
{
    int error;

    if (default_deadzone > FLASH_GFN_MAX_DEADZONE)
        return -EINVAL;

    error = input_register_handler(&flash_gfn_handler);
    if (error)
        pr_err("flash_gfn_gamepad: input handler registration failed: %d\n",
               error);
    return error;
}

static void __exit flash_gfn_exit(void)
{
    input_unregister_handler(&flash_gfn_handler);
}

module_init(flash_gfn_init);
module_exit(flash_gfn_exit);

MODULE_AUTHOR("FLASH Linux Tools");
MODULE_DESCRIPTION("Kernel-side Xbox/PlayStation gamepad normalizer for GeForce NOW browser input");
MODULE_LICENSE("GPL");
MODULE_VERSION(FLASH_GFN_VERSION);
