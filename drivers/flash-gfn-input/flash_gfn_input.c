// SPDX-License-Identifier: GPL-2.0-only
/*
 * FLASH GeForce NOW kernel input mapper.
 *
 * A kernel-resident Steam-Input-style compatibility layer for browser gamepads.
 * It grabs supported physical gamepads, applies a family profile and exposes
 * one canonical Microsoft Xbox 360-compatible input device to evdev/Chromium.
 *
 * Profile persistence and UI policy live in a small root-owned userspace
 * manager; controller event translation itself happens here in the kernel.
 */

#include <linux/atomic.h>
#include <linux/bitops.h>
#include <linux/device.h>
#include <linux/input.h>
#include <linux/input-event-codes.h>
#include <linux/jiffies.h>
#include <linux/kernel.h>
#include <linux/limits.h>
#include <linux/math64.h>
#include <linux/module.h>
#include <linux/slab.h>
#include <linux/spinlock.h>
#include <linux/string.h>
#include <linux/sysfs.h>
#include <linux/workqueue.h>

#define FLASH_GFN_VERSION "1.0.0"
#define FLASH_GFN_NAME "FLASH GeForce NOW Kernel Gamepad"
#define FLASH_GFN_PHYS "flash-gfn-input"

#define FLASH_XBOX_VENDOR 0x045e
#define FLASH_XBOX_PRODUCT 0x028e
#define FLASH_SONY_VENDOR 0x054c

#define FLASH_PS4_USB 0x05c4
#define FLASH_PS4_BT 0x09cc
#define FLASH_PS5 0x0ce6
#define FLASH_PS5_EDGE 0x0df2

#define FLASH_DEFAULT_DEADZONE_XBOX 3
#define FLASH_DEFAULT_DEADZONE_PLAYSTATION 3
#define FLASH_DEFAULT_DEADZONE_GENERIC 4

#define FLASH_AXIS_NONE U16_MAX
#define FLASH_BUTTON_NONE U16_MAX
#define FLASH_MAP_TEXT_MAX 512

enum flash_gfn_family {
	FLASH_PROFILE_GENERIC = 0,
	FLASH_PROFILE_XBOX360,
	FLASH_PROFILE_DUALSHOCK4,
	FLASH_PROFILE_DUALSENSE,
	FLASH_PROFILE_DUALSENSE_EDGE,
};

enum flash_gfn_axis_kind {
	FLASH_AXIS_NONE_KIND = 0,
	FLASH_AXIS_STICK,
	FLASH_AXIS_TRIGGER,
	FLASH_AXIS_HAT,
};

static struct workqueue_struct *flash_gfn_wq;

struct flash_gfn_state {
	struct input_handle handle;
	struct input_dev *source;
	struct input_dev *virtual;
	struct work_struct register_work;
	struct work_struct cleanup_work;
	enum flash_gfn_family family;
	char family_name[24];
	u64 profile_id;

	spinlock_t config_lock;
	unsigned int deadzone;
	u16 button_override[KEY_CNT];
	u16 axis_override[ABS_CNT];
	unsigned long invert_axes[BITS_TO_LONGS(ABS_CNT)];
	unsigned long dpad_state;

	u16 default_axis[ABS_CNT];
	u8 axis_kind[ABS_CNT];
	atomic_t stopping;
	atomic_t detached;
	bool grabbed;
	bool opened;
	bool registered;
	bool ready;
};

static const char *flash_gfn_family_name(enum flash_gfn_family family)
{
	switch (family) {
	case FLASH_PROFILE_XBOX360:
		return "xbox360";
	case FLASH_PROFILE_DUALSHOCK4:
		return "dualshock4";
	case FLASH_PROFILE_DUALSENSE:
		return "dualsense";
	case FLASH_PROFILE_DUALSENSE_EDGE:
		return "dualsense-edge";
	default:
		return "generic";
	}
}

static u64 flash_hash_string(u64 hash, const char *text)
{
	if (!text)
		return hash;

	while (*text) {
		hash ^= (u8)*text++;
		hash *= 1099511628211ULL;
	}
	return hash;
}

/*
 * This is a stable non-cryptographic profile key, not an authentication token.
 * The controller serial is included in the hash but never exposed in sysfs.
 * If a device has neither uniq nor phys, identical VID:PID/name devices share
 * the fallback profile identity.
 */
static u64 flash_profile_hash(struct input_dev *dev)
{
	u64 hash = 14695981039346656037ULL;
	char ids[40];

	snprintf(ids, sizeof(ids), "%04x:%04x:%04x:%04x",
		 dev->id.bustype, dev->id.vendor,
		 dev->id.product, dev->id.version);
	hash = flash_hash_string(hash, ids);
	hash = flash_hash_string(hash, dev->name);
	hash = flash_hash_string(hash, dev->uniq);
	if (!dev->uniq || !dev->uniq[0])
		hash = flash_hash_string(hash, dev->phys);
	return hash;
}

static enum flash_gfn_family flash_detect_family(struct input_dev *dev)
{
	if (dev->id.vendor == FLASH_SONY_VENDOR) {
		switch (dev->id.product) {
		case FLASH_PS4_USB:
		case FLASH_PS4_BT:
			return FLASH_PROFILE_DUALSHOCK4;
		case FLASH_PS5:
			return FLASH_PROFILE_DUALSENSE;
		case FLASH_PS5_EDGE:
			return FLASH_PROFILE_DUALSENSE_EDGE;
		default:
			break;
		}
	}

	if ((dev->id.vendor == FLASH_XBOX_VENDOR &&
	     (dev->id.product == 0x028e ||
	      dev->id.product == 0x0719 ||
	      dev->id.product == 0x02a1)) ||
	    (dev->name && (strnstr(dev->name, "Xbox 360", 128) ||
			   strnstr(dev->name, "X-Box 360", 128))))
		return FLASH_PROFILE_XBOX360;

	return FLASH_PROFILE_GENERIC;
}

static bool flash_is_our_virtual_device(struct input_dev *dev)
{
	if (!dev->phys)
		return false;

	return !strncmp(dev->phys, FLASH_GFN_PHYS, strlen(FLASH_GFN_PHYS));
}

static bool flash_has_axis(struct input_dev *dev, unsigned int code)
{
	return code < ABS_CNT && test_bit(code, dev->absbit) && dev->absinfo;
}

static bool flash_is_centered_axis(struct input_dev *dev, unsigned int code)
{
	const struct input_absinfo *info;

	if (!flash_has_axis(dev, code))
		return false;

	info = &dev->absinfo[code];
	return info->minimum < 0 && info->maximum > 0;
}

static void flash_set_axis(struct flash_gfn_state *state,
			   unsigned int source, unsigned int target,
			   enum flash_gfn_axis_kind kind)
{
	if (source >= ABS_CNT || target >= ABS_CNT)
		return;
	if (!flash_has_axis(state->source, source))
		return;

	state->default_axis[source] = target;
	state->axis_kind[source] = kind;
}

static void flash_build_default_axes(struct flash_gfn_state *state)
{
	struct input_dev *source = state->source;
	bool has_right_stick;

	memset(state->default_axis, 0xff, sizeof(state->default_axis));
	memset(state->axis_kind, 0, sizeof(state->axis_kind));

	flash_set_axis(state, ABS_X, ABS_X, FLASH_AXIS_STICK);
	flash_set_axis(state, ABS_Y, ABS_Y, FLASH_AXIS_STICK);

	has_right_stick = flash_has_axis(source, ABS_RX) &&
			  flash_has_axis(source, ABS_RY);
	if (has_right_stick) {
		flash_set_axis(state, ABS_RX, ABS_RX, FLASH_AXIS_STICK);
		flash_set_axis(state, ABS_RY, ABS_RY, FLASH_AXIS_STICK);
	} else if (flash_is_centered_axis(source, ABS_Z) &&
		   flash_is_centered_axis(source, ABS_RZ)) {
		/* Some legacy HID devices report the second stick on Z/RZ. */
		flash_set_axis(state, ABS_Z, ABS_RX, FLASH_AXIS_STICK);
		flash_set_axis(state, ABS_RZ, ABS_RY, FLASH_AXIS_STICK);
	}

	/*
	 * Detect triggers independently of the right-stick pair. Common xpad
	 * and PlayStation devices expose RX/RY for the right stick and Z/RZ
	 * simultaneously for the analog triggers; the two pairs must coexist.
	 * Only claim Z/RZ as triggers if they were not consumed as a legacy
	 * centered Z/RZ right-stick pair above.
	 */
	if (state->axis_kind[ABS_Z] == FLASH_AXIS_NONE_KIND &&
	    flash_has_axis(source, ABS_Z))
		flash_set_axis(state, ABS_Z, ABS_Z, FLASH_AXIS_TRIGGER);
	if (state->axis_kind[ABS_RZ] == FLASH_AXIS_NONE_KIND &&
	    flash_has_axis(source, ABS_RZ))
		flash_set_axis(state, ABS_RZ, ABS_RZ, FLASH_AXIS_TRIGGER);

	if (state->axis_kind[ABS_Z] == FLASH_AXIS_NONE_KIND &&
	    flash_has_axis(source, ABS_BRAKE))
		flash_set_axis(state, ABS_BRAKE, ABS_Z, FLASH_AXIS_TRIGGER);
	if (state->axis_kind[ABS_RZ] == FLASH_AXIS_NONE_KIND &&
	    flash_has_axis(source, ABS_GAS))
		flash_set_axis(state, ABS_GAS, ABS_RZ, FLASH_AXIS_TRIGGER);

	flash_set_axis(state, ABS_HAT0X, ABS_HAT0X, FLASH_AXIS_HAT);
	flash_set_axis(state, ABS_HAT0Y, ABS_HAT0Y, FLASH_AXIS_HAT);
}

static bool flash_supported_output_button(unsigned int code)
{
	switch (code) {
	case BTN_SOUTH:
	case BTN_EAST:
	case BTN_WEST:
	case BTN_NORTH:
	case BTN_TL:
	case BTN_TR:
	case BTN_SELECT:
	case BTN_START:
	case BTN_MODE:
	case BTN_THUMBL:
	case BTN_THUMBR:
		return true;
	default:
		return false;
	}
}

static bool flash_supported_button(unsigned int code)
{
	if (flash_supported_output_button(code))
		return true;
	switch (code) {
	case BTN_DPAD_UP:
	case BTN_DPAD_DOWN:
	case BTN_DPAD_LEFT:
	case BTN_DPAD_RIGHT:
		return true;
	default:
		return code >= BTN_TRIGGER_HAPPY1 &&
		       code <= BTN_TRIGGER_HAPPY40;
	}
}

static bool flash_supported_axis(unsigned int code)
{
	switch (code) {
	case ABS_X:
	case ABS_Y:
	case ABS_RX:
	case ABS_RY:
	case ABS_Z:
	case ABS_RZ:
	case ABS_HAT0X:
	case ABS_HAT0Y:
		return true;
	default:
		return false;
	}
}

static int flash_normalize_stick(int value, int minimum, int maximum,
				 unsigned int deadzone)
{
	s64 center, scaled, magnitude, threshold, limit;

	if (maximum <= minimum)
		return 0;

	center = ((s64)minimum + maximum + 1) / 2;
	if (value > maximum)
		value = maximum;
	else if (value < minimum)
		value = minimum;

	if (value >= center) {
		limit = 32767;
		scaled = div_s64(((s64)value - center) * limit,
				 max_t(s64, 1, (s64)maximum - center));
	} else {
		limit = 32768;
		scaled = div_s64(((s64)value - center) * limit,
				 max_t(s64, 1, center - (s64)minimum));
	}

	if (scaled > 32767)
		scaled = 32767;
	else if (scaled < -32768)
		scaled = -32768;

	magnitude = scaled < 0 ? -scaled : scaled;
	threshold = div_s64(limit * min_t(unsigned int, deadzone, 25), 100);
	if (magnitude <= threshold)
		return 0;

	magnitude = div_s64((magnitude - threshold) * limit,
			    max_t(s64, 1, limit - threshold));
	return scaled < 0 ? -(int)magnitude : (int)magnitude;
}

static int flash_normalize_trigger(int value, int minimum, int maximum)
{
	s64 scaled;

	if (maximum <= minimum)
		return 0;
	if (value < minimum)
		value = minimum;
	else if (value > maximum)
		value = maximum;

	scaled = div_s64(((s64)value - minimum) * 255,
			 (s64)maximum - minimum);
	return clamp_t(s64, scaled, 0, 255);
}

static int flash_normalize_hat(int value, int minimum, int maximum)
{
	s64 center;

	if (maximum <= minimum)
		return 0;
	if (value < minimum)
		value = minimum;
	else if (value > maximum)
		value = maximum;

	center = ((s64)minimum + maximum + 1) / 2;
	if (value < center)
		return -1;
	if (value > center)
		return 1;
	return 0;
}

static unsigned int flash_default_button_target(
	struct flash_gfn_state *state, unsigned int source_code)
{
	if (state->family == FLASH_PROFILE_DUALSHOCK4 ||
	    state->family == FLASH_PROFILE_DUALSENSE ||
	    state->family == FLASH_PROFILE_DUALSENSE_EDGE) {
		/*
		 * Chromium's MapperXInputStyleGamepad consumes joydev button
		 * indices 0..3 as South, East, X, Y. Linux joydev orders keys
		 * by event-code value, so BTN_NORTH precedes BTN_WEST.
		 *
		 * xpad already emits physical Xbox X on BTN_NORTH and Y on
		 * BTN_WEST. hid-playstation reports Square (physical X/left)
		 * on BTN_WEST and Triangle (physical Y/top) on BTN_NORTH.
		 * Swap only the Sony family so both end in the same X/Y index
		 * order consumed by Chromium's Xbox-compatible mapper.
		 */
		if (source_code == BTN_NORTH)
			return BTN_WEST;
		if (source_code == BTN_WEST)
			return BTN_NORTH;
	}
	return source_code;
}


static bool flash_is_dpad_button(unsigned int code)
{
	return code == BTN_DPAD_UP || code == BTN_DPAD_DOWN ||
	       code == BTN_DPAD_LEFT || code == BTN_DPAD_RIGHT;
}

static void flash_report_dpad_button(struct flash_gfn_state *state,
				     unsigned int source_code, int value)
{
	unsigned int bit;
	int horizontal, vertical;

	/* Prefer the real hat axes when the physical driver provides them. */
	if (flash_has_axis(state->source, ABS_HAT0X) &&
	    flash_has_axis(state->source, ABS_HAT0Y))
		return;

	switch (source_code) {
	case BTN_DPAD_UP:
		bit = 0;
		break;
	case BTN_DPAD_DOWN:
		bit = 1;
		break;
	case BTN_DPAD_LEFT:
		bit = 2;
		break;
	case BTN_DPAD_RIGHT:
		bit = 3;
		break;
	default:
		return;
	}

	if (value)
		set_bit(bit, &state->dpad_state);
	else
		clear_bit(bit, &state->dpad_state);

	horizontal = (test_bit(3, &state->dpad_state) ? 1 : 0) -
		     (test_bit(2, &state->dpad_state) ? 1 : 0);
	vertical = (test_bit(1, &state->dpad_state) ? 1 : 0) -
		   (test_bit(0, &state->dpad_state) ? 1 : 0);

	input_report_abs(state->virtual, ABS_HAT0X,
			 clamp_t(int, horizontal, -1, 1));
	input_report_abs(state->virtual, ABS_HAT0Y,
			 clamp_t(int, vertical, -1, 1));
}


static void flash_report_button(struct flash_gfn_state *state,
				unsigned int source_code, int value)
{
	unsigned long flags;
	unsigned int target = source_code;
	u16 override;

	if (source_code >= KEY_CNT || !flash_supported_button(source_code))
		return;

	spin_lock_irqsave(&state->config_lock, flags);
	override = state->button_override[source_code];
	spin_unlock_irqrestore(&state->config_lock, flags);

	if (override == FLASH_BUTTON_NONE && flash_is_dpad_button(source_code)) {
		flash_report_dpad_button(state, source_code, value);
		return;
	}
	/* Extra HID buttons (e.g. DualSense Edge paddles) are opt-in per profile. */
	if (override == FLASH_BUTTON_NONE &&
	    source_code >= BTN_TRIGGER_HAPPY1 &&
	    source_code <= BTN_TRIGGER_HAPPY40)
		return;

	if (override != FLASH_BUTTON_NONE)
		target = override;
	else
		target = flash_default_button_target(state, source_code);

	if (!flash_supported_output_button(target) ||
	    !test_bit(target, state->virtual->keybit))
		return;

	input_report_key(state->virtual, target, value);
}

static void flash_report_axis(struct flash_gfn_state *state,
			      unsigned int source_code, int value)
{
	const struct input_absinfo *info;
	unsigned long flags;
	unsigned int target, deadzone;
	bool invert;
	u16 override;
	u8 kind;
	int result;

	if (source_code >= ABS_CNT || !flash_has_axis(state->source, source_code))
		return;

	spin_lock_irqsave(&state->config_lock, flags);
	override = state->axis_override[source_code];
	deadzone = state->deadzone;
	invert = test_bit(source_code, state->invert_axes);
	spin_unlock_irqrestore(&state->config_lock, flags);

	target = override != FLASH_AXIS_NONE ? override :
		 state->default_axis[source_code];
	if (target == FLASH_AXIS_NONE || target >= ABS_CNT)
		return;

	kind = override != FLASH_AXIS_NONE ?
		((target == ABS_Z || target == ABS_RZ) ?
		 FLASH_AXIS_TRIGGER :
		 ((target == ABS_HAT0X || target == ABS_HAT0Y) ?
		  FLASH_AXIS_HAT : FLASH_AXIS_STICK)) :
		state->axis_kind[source_code];

	if (kind == FLASH_AXIS_NONE_KIND)
		return;

	info = &state->source->absinfo[source_code];
	switch (kind) {
	case FLASH_AXIS_STICK:
		result = flash_normalize_stick(value, info->minimum,
					       info->maximum, deadzone);
		break;
	case FLASH_AXIS_TRIGGER:
		result = flash_normalize_trigger(value, info->minimum,
						 info->maximum);
		break;
	case FLASH_AXIS_HAT:
		result = flash_normalize_hat(value, info->minimum,
					     info->maximum);
		break;
	default:
		return;
	}

	if (invert) {
		if (kind == FLASH_AXIS_TRIGGER)
			result = 255 - result;
		else
			result = -result;
	}

	if (target == ABS_HAT0X || target == ABS_HAT0Y)
		result = clamp_t(int, result, -1, 1);
	else if (target == ABS_Z || target == ABS_RZ)
		result = clamp_t(int, result, 0, 255);
	else
		result = clamp_t(int, result, -32768, 32767);

	input_report_abs(state->virtual, target, result);
}

static void __flash_resync_virtual_state_locked(struct flash_gfn_state *state)
{
	DECLARE_BITMAP(pressed, KEY_CNT);
	int axis_values[ABS_CNT] = { 0 };
	unsigned int code;

	lockdep_assert_held(&state->source->event_lock);
	bitmap_copy(pressed, state->source->key, KEY_CNT);
	for_each_set_bit(code, state->source->absbit, ABS_CNT) {
		if (state->source->absinfo)
			axis_values[code] = state->source->absinfo[code].value;
	}

	/* Release every browser-facing control before publishing the new map. */
	state->dpad_state = 0;
	for_each_set_bit(code, state->virtual->keybit, KEY_CNT) {
		if (flash_supported_button(code))
			input_report_key(state->virtual, code, 0);
	}
	for_each_set_bit(code, state->virtual->absbit, ABS_CNT)
		input_report_abs(state->virtual, code, 0);

	/* Replay current physical state using the just-committed profile. */
	for_each_set_bit(code, pressed, KEY_CNT)
		flash_report_button(state, code, 1);
	for_each_set_bit(code, state->source->absbit, ABS_CNT)
		flash_report_axis(state, code, axis_values[code]);
	input_sync(state->virtual);
}

static void flash_resync_virtual_state(struct flash_gfn_state *state)
{
	unsigned long flags;

	if (!READ_ONCE(state->ready) || !state->virtual)
		return;

	spin_lock_irqsave(&state->source->event_lock, flags);
	if (READ_ONCE(state->ready))
		__flash_resync_virtual_state_locked(state);
	spin_unlock_irqrestore(&state->source->event_lock, flags);
}

static void flash_prime_virtual_state(struct flash_gfn_state *state)
{
	flash_resync_virtual_state(state);
}

static void flash_gfn_event(struct input_handle *handle,
			    unsigned int type, unsigned int code, int value)
{
	struct flash_gfn_state *state =
		container_of(handle, struct flash_gfn_state, handle);

	/* Input-core invokes this callback under event_lock with IRQs disabled. */
	if (!READ_ONCE(state->ready) || atomic_read(&state->stopping))
		return;

	switch (type) {
	case EV_KEY:
		flash_report_button(state, code, value);
		break;
	case EV_ABS:
		flash_report_axis(state, code, value);
		break;
	case EV_SYN:
		if (code == SYN_REPORT)
			input_sync(state->virtual);
		break;
	default:
		break;
	}
}

static ssize_t flash_profile_show(struct device *dev,
				  struct device_attribute *attr, char *buf)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));

	return sysfs_emit(buf, "%s\n", state->family_name);
}
static DEVICE_ATTR_RO(flash_profile);

static ssize_t flash_profile_id_show(struct device *dev,
				     struct device_attribute *attr, char *buf)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));

	return sysfs_emit(buf, "%016llx\n",
			  (unsigned long long)state->profile_id);
}
static DEVICE_ATTR_RO(flash_profile_id);

static ssize_t flash_deadzone_show(struct device *dev,
				   struct device_attribute *attr, char *buf)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));
	unsigned long flags;
	unsigned int value;

	spin_lock_irqsave(&state->config_lock, flags);
	value = state->deadzone;
	spin_unlock_irqrestore(&state->config_lock, flags);
	return sysfs_emit(buf, "%u\n", value);
}

static ssize_t flash_deadzone_store(struct device *dev,
				    struct device_attribute *attr,
				    const char *buf, size_t count)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));
	unsigned int value;
	unsigned long flags;
	int error;

	error = kstrtouint(buf, 10, &value);
	if (error)
		return error;
	if (value > 25)
		return -ERANGE;

	spin_lock_irqsave(&state->config_lock, flags);
	state->deadzone = value;
	spin_unlock_irqrestore(&state->config_lock, flags);
	flash_resync_virtual_state(state);
	return count;
}
static DEVICE_ATTR_RW(flash_deadzone);

static ssize_t flash_button_map_show(struct device *dev,
				     struct device_attribute *attr, char *buf)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));
	unsigned long flags;
	ssize_t used = 0;
	unsigned int code;
	u16 target;

	spin_lock_irqsave(&state->config_lock, flags);
	for (code = 0; code < KEY_CNT && used < PAGE_SIZE - 24; code++) {
		target = state->button_override[code];
		if (target == FLASH_BUTTON_NONE)
			continue;
		used += sysfs_emit_at(buf, used, "%s%u:%u",
				      used ? "," : "", code, target);
	}
	spin_unlock_irqrestore(&state->config_lock, flags);
	used += sysfs_emit_at(buf, used, "\n");
	return used;
}

static ssize_t flash_button_map_store(struct device *dev,
				      struct device_attribute *attr,
				      const char *buf, size_t count)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));
	u16 *new_map;
	char *copy, *cursor, *token;
	DECLARE_BITMAP(output_targets, KEY_CNT);
	unsigned long flags;
	unsigned int source, target, mapped_target;
	int consumed, error = 0;

	if (count > FLASH_MAP_TEXT_MAX)
		return -E2BIG;

	new_map = kmalloc_array(KEY_CNT, sizeof(*new_map), GFP_KERNEL);
	copy = kstrndup(buf, count, GFP_KERNEL);
	if (!new_map || !copy) {
		error = -ENOMEM;
		goto out;
	}
	memset(new_map, 0xff, KEY_CNT * sizeof(*new_map));
	strim(copy);
	cursor = copy;

	while ((token = strsep(&cursor, ",")) != NULL) {
		token = strim(token);
		if (!*token)
			continue;
		consumed = 0;
		if (sscanf(token, "%u:%u%n", &source, &target, &consumed) != 2 ||
		    token[consumed] != '\0') {
			error = -EINVAL;
			goto out;
		}
		if (source >= KEY_CNT || target >= KEY_CNT ||
		    !test_bit(source, state->source->keybit) ||
		    !flash_supported_button(source) ||
		    !flash_supported_output_button(target) ||
		    !test_bit(target, state->virtual->keybit)) {
			error = -ERANGE;
			goto out;
		}
		new_map[source] = target;
	}

	bitmap_zero(output_targets, KEY_CNT);
	for_each_set_bit(source, state->source->keybit, KEY_CNT) {
		if (!flash_supported_button(source))
			continue;
		if ((flash_is_dpad_button(source) ||
		     (source >= BTN_TRIGGER_HAPPY1 && source <= BTN_TRIGGER_HAPPY40)) &&
		    new_map[source] == FLASH_BUTTON_NONE)
			continue;
		mapped_target = new_map[source] != FLASH_BUTTON_NONE ?
			new_map[source] :
			flash_default_button_target(state, source);
		if (mapped_target >= KEY_CNT ||
		    !test_bit(mapped_target, state->virtual->keybit)) {
			error = -ERANGE;
			goto out;
		}
		if (test_bit(mapped_target, output_targets)) {
			error = -EINVAL;
			goto out;
		}
		set_bit(mapped_target, output_targets);
	}

	spin_lock_irqsave(&state->config_lock, flags);
	memcpy(state->button_override, new_map,
	       KEY_CNT * sizeof(*new_map));
	spin_unlock_irqrestore(&state->config_lock, flags);
	flash_resync_virtual_state(state);
	error = 0;
out:
	kfree(copy);
	kfree(new_map);
	return error ? error : count;
}
static DEVICE_ATTR_RW(flash_button_map);

static ssize_t flash_axis_map_show(struct device *dev,
				   struct device_attribute *attr, char *buf)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));
	unsigned long flags;
	ssize_t used = 0;
	unsigned int code;
	u16 target;

	spin_lock_irqsave(&state->config_lock, flags);
	for (code = 0; code < ABS_CNT && used < PAGE_SIZE - 24; code++) {
		target = state->axis_override[code];
		if (target == FLASH_AXIS_NONE)
			continue;
		used += sysfs_emit_at(buf, used, "%s%u:%u",
				      used ? "," : "", code, target);
	}
	spin_unlock_irqrestore(&state->config_lock, flags);
	used += sysfs_emit_at(buf, used, "\n");
	return used;
}

static ssize_t flash_axis_map_store(struct device *dev,
				    struct device_attribute *attr,
				    const char *buf, size_t count)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));
	u16 *new_map;
	char *copy, *cursor, *token;
	DECLARE_BITMAP(output_axes, ABS_CNT);
	unsigned long flags;
	unsigned int source, target;
	int consumed, error = 0;

	if (count > FLASH_MAP_TEXT_MAX)
		return -E2BIG;

	new_map = kmalloc_array(ABS_CNT, sizeof(*new_map), GFP_KERNEL);
	copy = kstrndup(buf, count, GFP_KERNEL);
	if (!new_map || !copy) {
		error = -ENOMEM;
		goto out;
	}
	memset(new_map, 0xff, ABS_CNT * sizeof(*new_map));
	strim(copy);
	cursor = copy;

	while ((token = strsep(&cursor, ",")) != NULL) {
		token = strim(token);
		if (!*token)
			continue;
		consumed = 0;
		if (sscanf(token, "%u:%u%n", &source, &target, &consumed) != 2 ||
		    token[consumed] != '\0') {
			error = -EINVAL;
			goto out;
		}
		if (source >= ABS_CNT || target >= ABS_CNT ||
		    !flash_has_axis(state->source, source) ||
		    !flash_supported_axis(target) ||
		    !test_bit(target, state->virtual->absbit)) {
			error = -ERANGE;
			goto out;
		}
		new_map[source] = target;
	}

	bitmap_zero(output_axes, ABS_CNT);
	for_each_set_bit(source, state->source->absbit, ABS_CNT) {
		if (!flash_has_axis(state->source, source))
			continue;
		target = new_map[source] != FLASH_AXIS_NONE ?
			new_map[source] : state->default_axis[source];
		if (target == FLASH_AXIS_NONE)
			continue;
		if (target >= ABS_CNT || !test_bit(target, state->virtual->absbit)) {
			error = -ERANGE;
			goto out;
		}
		if (test_bit(target, output_axes)) {
			error = -EINVAL;
			goto out;
		}
		set_bit(target, output_axes);
	}

	spin_lock_irqsave(&state->config_lock, flags);
	memcpy(state->axis_override, new_map,
	       ABS_CNT * sizeof(*new_map));
	spin_unlock_irqrestore(&state->config_lock, flags);
	flash_resync_virtual_state(state);
	error = 0;
out:
	kfree(copy);
	kfree(new_map);
	return error ? error : count;
}
static DEVICE_ATTR_RW(flash_axis_map);

static ssize_t flash_invert_axes_show(struct device *dev,
				      struct device_attribute *attr, char *buf)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));
	unsigned long flags;
	ssize_t used = 0;
	unsigned int code;

	spin_lock_irqsave(&state->config_lock, flags);
	for_each_set_bit(code, state->invert_axes, ABS_CNT) {
		used += sysfs_emit_at(buf, used, "%s%u",
				      used ? "," : "", code);
		if (used >= PAGE_SIZE - 16)
			break;
	}
	spin_unlock_irqrestore(&state->config_lock, flags);
	used += sysfs_emit_at(buf, used, "\n");
	return used;
}

static ssize_t flash_invert_axes_store(struct device *dev,
				       struct device_attribute *attr,
				       const char *buf, size_t count)
{
	struct flash_gfn_state *state = input_get_drvdata(to_input_dev(dev));
	DECLARE_BITMAP(new_map, ABS_CNT);
	char *copy, *cursor, *token;
	unsigned long flags;
	unsigned int source;
	int error = 0;

	if (count > FLASH_MAP_TEXT_MAX)
		return -E2BIG;

	bitmap_zero(new_map, ABS_CNT);
	copy = kstrndup(buf, count, GFP_KERNEL);
	if (!copy)
		return -ENOMEM;
	strim(copy);
	cursor = copy;

	while ((token = strsep(&cursor, ",")) != NULL) {
		token = strim(token);
		if (!*token)
			continue;
		error = kstrtouint(token, 10, &source);
		if (error)
			goto out;
		if (source >= ABS_CNT || !flash_has_axis(state->source, source)) {
			error = -ERANGE;
			goto out;
		}
		set_bit(source, new_map);
	}

	spin_lock_irqsave(&state->config_lock, flags);
	bitmap_copy(state->invert_axes, new_map, ABS_CNT);
	spin_unlock_irqrestore(&state->config_lock, flags);
	flash_resync_virtual_state(state);
out:
	kfree(copy);
	return error ? error : count;
}
static DEVICE_ATTR_RW(flash_invert_axes);

static struct attribute *flash_gfn_attributes[] = {
	&dev_attr_flash_profile.attr,
	&dev_attr_flash_profile_id.attr,
	&dev_attr_flash_deadzone.attr,
	&dev_attr_flash_button_map.attr,
	&dev_attr_flash_axis_map.attr,
	&dev_attr_flash_invert_axes.attr,
	NULL,
};

static const struct attribute_group flash_gfn_attribute_group = {
	.attrs = flash_gfn_attributes,
};

static const struct attribute_group *flash_gfn_attribute_groups[] = {
	&flash_gfn_attribute_group,
	NULL,
};

static void flash_setup_virtual_capabilities(struct input_dev *virtual)
{
	/*
	 * Keep declaration order identical to Linux joydev's ascending key-code
	 * enumeration used by Chromium's MapperXInputStyleGamepad:
	 * South, East, North, West, TL, TR, Select, Start, Mode, ThumbL, ThumbR.
	 * Trigger and D-pad controls are axes, not extra EV_KEY buttons.
	 */
	input_set_capability(virtual, EV_KEY, BTN_SOUTH);
	input_set_capability(virtual, EV_KEY, BTN_EAST);
	input_set_capability(virtual, EV_KEY, BTN_NORTH);
	input_set_capability(virtual, EV_KEY, BTN_WEST);
	input_set_capability(virtual, EV_KEY, BTN_TL);
	input_set_capability(virtual, EV_KEY, BTN_TR);
	input_set_capability(virtual, EV_KEY, BTN_SELECT);
	input_set_capability(virtual, EV_KEY, BTN_START);
	input_set_capability(virtual, EV_KEY, BTN_MODE);
	input_set_capability(virtual, EV_KEY, BTN_THUMBL);
	input_set_capability(virtual, EV_KEY, BTN_THUMBR);

	/*
	 * joydev enumerates ABS_* codes in numeric order. Chromium consumes
	 * axes 0/1 as left stick, axis 2 as left trigger, 3/4 as right stick,
	 * 5 as right trigger and 6/7 as D-pad HAT X/Y.
	 */
	input_set_abs_params(virtual, ABS_X, -32768, 32767, 16, 128);
	input_set_abs_params(virtual, ABS_Y, -32768, 32767, 16, 128);
	input_set_abs_params(virtual, ABS_Z, 0, 255, 0, 0);
	input_set_abs_params(virtual, ABS_RX, -32768, 32767, 16, 128);
	input_set_abs_params(virtual, ABS_RY, -32768, 32767, 16, 128);
	input_set_abs_params(virtual, ABS_RZ, 0, 255, 0, 0);
	input_set_abs_params(virtual, ABS_HAT0X, -1, 1, 0, 0);
	input_set_abs_params(virtual, ABS_HAT0Y, -1, 1, 0, 0);
}

static void flash_free_state(struct flash_gfn_state *state)
{
	kfree(state);
}

static void flash_detach_source(struct flash_gfn_state *state)
{
	/* A registration failure and unplug may race; detach the handle once. */
	if (atomic_xchg(&state->detached, 1))
		return;

	if (state->grabbed) {
		input_release_device(&state->handle);
		state->grabbed = false;
	}
	if (state->opened) {
		input_close_device(&state->handle);
		state->opened = false;
	}
	input_unregister_handle(&state->handle);
}

/*
 * input_handler.connect() and disconnect() run under input_mutex. Registering
 * or unregistering an input_dev from those callbacks would recursively acquire
 * input_mutex and deadlock hot-plug. Keep both operations on this ordered
 * workqueue; its ordering also guarantees cleanup runs after registration.
 */
static void flash_gfn_register_work(struct work_struct *work)
{
	struct flash_gfn_state *state =
		container_of(work, struct flash_gfn_state, register_work);
	struct input_dev *virtual = state->virtual;
	int error;

	if (atomic_read(&state->stopping) || !virtual)
		return;

	error = input_register_device(virtual);
	if (error) {
		pr_err("flash_gfn_input: cannot register virtual gamepad: %d\n",
		       error);
		state->virtual = NULL;
		input_free_device(virtual);
		atomic_set(&state->stopping, 1);
		WRITE_ONCE(state->ready, false);
		flash_detach_source(state);
		queue_work(flash_gfn_wq, &state->cleanup_work);
		return;
	}

	state->registered = true;
	if (atomic_read(&state->stopping))
		return;

	/* The profile daemon may now access sysfs; resync is event-lock serialized. */
	WRITE_ONCE(state->ready, true);
	flash_prime_virtual_state(state);
}

static void flash_gfn_cleanup_work(struct work_struct *work)
{
	struct flash_gfn_state *state =
		container_of(work, struct flash_gfn_state, cleanup_work);
	struct input_dev *virtual = state->virtual;
	unsigned long flags;

	/* The ordered queue ensures register_work has finished before cleanup. */
	WRITE_ONCE(state->ready, false);

	/*
	 * Event callbacks run under source->event_lock. Drain any callback that
	 * observed ready=true before unplug cleared it, before unregistering the
	 * virtual device or releasing the source device reference.
	 */
	spin_lock_irqsave(&state->source->event_lock, flags);
	spin_unlock_irqrestore(&state->source->event_lock, flags);

	if (virtual) {
		if (state->registered)
			input_unregister_device(virtual);
		else
			input_free_device(virtual);
	}
	/* Keep the pointer valid until device removal has drained sysfs callbacks. */
	state->virtual = NULL;
	put_device(&state->source->dev);
	flash_free_state(state);
}

static void flash_gfn_disconnect(struct input_handle *handle)
{
	struct flash_gfn_state *state =
		container_of(handle, struct flash_gfn_state, handle);

	atomic_set(&state->stopping, 1);
	WRITE_ONCE(state->ready, false);
	flash_detach_source(state);
	queue_work(flash_gfn_wq, &state->cleanup_work);
}

static int flash_gfn_connect(struct input_handler *handler,
			     struct input_dev *source,
			     const struct input_device_id *id)
{
	struct flash_gfn_state *state;
	struct input_dev *virtual;
	int error;

	(void)id;

	if (flash_is_our_virtual_device(source))
		return -ENODEV;

	state = kzalloc(sizeof(*state), GFP_KERNEL);
	if (!state)
		return -ENOMEM;

	state->source = source;
	get_device(&source->dev);
	atomic_set(&state->stopping, 0);
	atomic_set(&state->detached, 0);
	INIT_WORK(&state->register_work, flash_gfn_register_work);
	INIT_WORK(&state->cleanup_work, flash_gfn_cleanup_work);

	state->family = flash_detect_family(source);
	strscpy(state->family_name, flash_gfn_family_name(state->family),
		sizeof(state->family_name));
	state->profile_id = flash_profile_hash(source);
	state->deadzone =
		state->family == FLASH_PROFILE_XBOX360 ?
		FLASH_DEFAULT_DEADZONE_XBOX :
		(state->family == FLASH_PROFILE_DUALSHOCK4 ||
		 state->family == FLASH_PROFILE_DUALSENSE ||
		 state->family == FLASH_PROFILE_DUALSENSE_EDGE) ?
		FLASH_DEFAULT_DEADZONE_PLAYSTATION :
		FLASH_DEFAULT_DEADZONE_GENERIC;
	spin_lock_init(&state->config_lock);

	memset(state->button_override, 0xff,
	       sizeof(state->button_override));
	memset(state->axis_override, 0xff,
	       sizeof(state->axis_override));
	flash_build_default_axes(state);

	virtual = input_allocate_device();
	if (!virtual) {
		error = -ENOMEM;
		goto err_put_source;
	}

	virtual->name = FLASH_GFN_NAME;
	virtual->phys = FLASH_GFN_PHYS;
	virtual->id.bustype = BUS_USB;
	virtual->id.vendor = FLASH_XBOX_VENDOR;
	virtual->id.product = FLASH_XBOX_PRODUCT;
	virtual->id.version = 0x0114;
	virtual->dev.parent = &source->dev;
	virtual->dev.groups = flash_gfn_attribute_groups;
	input_set_drvdata(virtual, state);
	flash_setup_virtual_capabilities(virtual);

	/* Publish the pointer before the deferred registration exposes sysfs. */
	state->virtual = virtual;
	state->handle.dev = source;
	state->handle.handler = handler;
	state->handle.name = "flash-gfn-input";

	error = input_register_handle(&state->handle);
	if (error)
		goto err_free_virtual;

	/*
	 * Grab before opening the physical device. This prevents a second
	 * userspace handler from receiving the original gamepad as soon as the
	 * new handler is attached. If an existing owner already grabbed it,
	 * leave that owner untouched and decline this device.
	 */
	error = input_grab_device(&state->handle);
	if (error)
		goto err_unregister_handle;
	state->grabbed = true;

	error = input_open_device(&state->handle);
	if (error)
		goto err_release_grab;
	state->opened = true;

	/*
	 * input_register_device() must run after connect() releases input_mutex.
	 * The ordered workqueue also serializes this with disconnect cleanup.
	 */
	if (WARN_ON_ONCE(!queue_work(flash_gfn_wq, &state->register_work))) {
		error = -EBUSY;
		goto err_close;
	}

	pr_info("flash_gfn_input: %s (%04x:%04x) -> %s profile=%s id=%016llx\n",
		source->name ? source->name : "unnamed gamepad",
		source->id.vendor, source->id.product, virtual->name,
		state->family_name, (unsigned long long)state->profile_id);
	return 0;

err_close:
	if (state->opened) {
		input_close_device(&state->handle);
		state->opened = false;
	}
err_release_grab:
	if (state->grabbed) {
		input_release_device(&state->handle);
		state->grabbed = false;
	}
err_unregister_handle:
	input_unregister_handle(&state->handle);
err_free_virtual:
	input_free_device(virtual);
	state->virtual = NULL;
err_put_source:
	put_device(&source->dev);
	kfree(state);
	return error;
}

static bool flash_gfn_match(struct input_handler *handler,
			    struct input_dev *dev)
{
	(void)handler;
	if (flash_is_our_virtual_device(dev))
		return false;
	if (!test_bit(EV_KEY, dev->evbit) ||
	    !test_bit(BTN_GAMEPAD, dev->keybit))
		return false;
	return true;
}

static const struct input_device_id flash_gfn_ids[] = {
	{
		.flags = INPUT_DEVICE_ID_MATCH_EVBIT |
			 INPUT_DEVICE_ID_MATCH_KEYBIT,
		.evbit = { BIT_MASK(EV_KEY) },
		.keybit = {
			[BIT_WORD(BTN_GAMEPAD)] = BIT_MASK(BTN_GAMEPAD),
		},
	},
	{ },
};
MODULE_DEVICE_TABLE(input, flash_gfn_ids);

static struct input_handler flash_gfn_handler = {
	.event = flash_gfn_event,
	.match = flash_gfn_match,
	.connect = flash_gfn_connect,
	.disconnect = flash_gfn_disconnect,
	.name = "flash-gfn-input",
	.id_table = flash_gfn_ids,
};

static int __init flash_gfn_init(void)
{
	int error;

	flash_gfn_wq = alloc_ordered_workqueue("flash-gfn-input",
					      WQ_MEM_RECLAIM);
	if (!flash_gfn_wq)
		return -ENOMEM;

	error = input_register_handler(&flash_gfn_handler);
	if (error) {
		flush_workqueue(flash_gfn_wq);
		destroy_workqueue(flash_gfn_wq);
		flash_gfn_wq = NULL;
		return error;
	}

	pr_info("flash_gfn_input: loaded v%s; kernel-side Xbox/PlayStation profile mapper active\n",
		FLASH_GFN_VERSION);
	return 0;
}

static void __exit flash_gfn_exit(void)
{
	input_unregister_handler(&flash_gfn_handler);
	flush_workqueue(flash_gfn_wq);
	destroy_workqueue(flash_gfn_wq);
	flash_gfn_wq = NULL;
	pr_info("flash_gfn_input: unloaded\n");
}

module_init(flash_gfn_init);
module_exit(flash_gfn_exit);

MODULE_AUTHOR("FLASH Linux Tools");
MODULE_DESCRIPTION("Kernel-side Steam Input-style Xbox/PlayStation gamepad mapper for GeForce NOW");
MODULE_LICENSE("GPL");
MODULE_VERSION(FLASH_GFN_VERSION);
