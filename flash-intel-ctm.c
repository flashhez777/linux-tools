/*
 * FLASH Intel color transform bridge.
 *
 * Uses the documented XRandR output CTM property. CTM is a per-CRTC DRM
 * color transform and may be absent on a driver, display server or output.
 * No raw GPU registers, DRM master acquisition, or privileged device writes.
 *
 * The 18 format-32 XRandR property elements represent nine S31.32 signed-
 * magnitude coefficients, low 32-bit word then high 32-bit word.
 */
#define _POSIX_C_SOURCE 200809L
#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/extensions/Xrandr.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CTM_NAME "CTM"
#define CTM_COEFFICIENTS 9
#define CTM_WORDS 18
#define CTM_SIGN_BIT (UINT64_C(1) << 63)
#define CTM_MAGNITUDE_MASK (CTM_SIGN_BIT - UINT64_C(1))
#define CTM_MAX_ABS 4.0

static int x_error_code;

static int capture_x_error(Display *display, XErrorEvent *event) {
    (void)display;
    x_error_code = event->error_code;
    return 0;
}

static void json_string(const char *text) {
    putchar('"');
    for (const unsigned char *p = (const unsigned char *)text; *p; ++p) {
        if (*p == '"' || *p == '\\') {
            putchar('\\');
            putchar(*p);
        } else if (*p < 0x20) {
            printf("\\u%04x", (unsigned int)*p);
        } else {
            putchar(*p);
        }
    }
    putchar('"');
}

static int parse_double(const char *text, double *value) {
    char *end = NULL;
    double parsed;
    if (!text || !*text) return -1;
    parsed = strtod(text, &end);
    if (!end || *end != '\0' || !isfinite(parsed)) return -1;
    if (fabs(parsed) > CTM_MAX_ABS) return -1;
    *value = parsed;
    return 0;
}

static uint64_t encode_s31_32(double value) {
    uint64_t magnitude = (uint64_t)llround(fabs(value) * 4294967296.0);
    if (value < 0.0) return magnitude | CTM_SIGN_BIT;
    return magnitude;
}

static double decode_s31_32(uint64_t encoded) {
    double value = (double)(encoded & CTM_MAGNITUDE_MASK) / 4294967296.0;
    return (encoded & CTM_SIGN_BIT) ? -value : value;
}

static int find_output(Display *display, const char *name,
                       RROutput *output, RRCrtc *crtc,
                       int *shared_crtc) {
    Window root = DefaultRootWindow(display);
    XRRScreenResources *resources = XRRGetScreenResourcesCurrent(display, root);
    int found = 0;
    int connected_on_crtc = 0;

    if (!resources) return -1;

    for (int i = 0; i < resources->noutput; ++i) {
        XRROutputInfo *info = XRRGetOutputInfo(display, resources, resources->outputs[i]);
        if (!info) continue;

        if (info->connection == RR_Connected && info->name &&
            info->nameLen >= 0 &&
            strlen(name) == (size_t)info->nameLen &&
            memcmp(name, info->name, (size_t)info->nameLen) == 0) {
            *output = resources->outputs[i];
            *crtc = info->crtc;
            found = 1;
        }
        XRRFreeOutputInfo(info);
    }

    if (found && *crtc != None) {
        for (int i = 0; i < resources->noutput; ++i) {
            XRROutputInfo *info = XRRGetOutputInfo(display, resources, resources->outputs[i]);
            if (!info) continue;
            if (info->connection == RR_Connected && info->crtc == *crtc)
                connected_on_crtc++;
            XRRFreeOutputInfo(info);
        }
    }

    XRRFreeScreenResources(resources);
    *shared_crtc = connected_on_crtc > 1;
    return found ? 0 : -1;
}

static int get_ctm(Display *display, RROutput output, Atom property,
                   double matrix[CTM_COEFFICIENTS], int *initialized) {
    Atom actual_type = None;
    int actual_format = 0;
    unsigned long n_items = 0;
    unsigned long bytes_after = 0;
    unsigned char *buffer = NULL;

    int status = XRRGetOutputProperty(
        display, output, property, 0, CTM_WORDS, False, False, XA_INTEGER,
        &actual_type, &actual_format, &n_items, &bytes_after, &buffer
    );

    if (status != Success) {
        if (buffer) XFree(buffer);
        return -1;
    }

    if (n_items == 0 && bytes_after == 0) {
        for (int i = 0; i < CTM_COEFFICIENTS; ++i)
            matrix[i] = (i % 4 == 0) ? 1.0 : 0.0;
        *initialized = 0;
        if (buffer) XFree(buffer);
        return 0;
    }

    if (actual_type != XA_INTEGER || actual_format != 32 ||
        n_items != CTM_WORDS || bytes_after != 0 || !buffer) {
        if (buffer) XFree(buffer);
        return -1;
    }

    const unsigned long *words = (const unsigned long *)buffer;
    for (int i = 0; i < CTM_COEFFICIENTS; ++i) {
        uint64_t low = (uint64_t)(words[i * 2] & 0xffffffffUL);
        uint64_t high = (uint64_t)(words[i * 2 + 1] & 0xffffffffUL);
        matrix[i] = decode_s31_32(low | (high << 32));
    }

    *initialized = 1;
    XFree(buffer);
    return 0;
}

static int set_ctm(Display *display, RROutput output, Atom property,
                   const double matrix[CTM_COEFFICIENTS]) {
    unsigned long words[CTM_WORDS];

    for (int i = 0; i < CTM_COEFFICIENTS; ++i) {
        if (!isfinite(matrix[i]) || fabs(matrix[i]) > CTM_MAX_ABS) return -1;
        uint64_t encoded = encode_s31_32(matrix[i]);
        words[i * 2] = (unsigned long)(encoded & UINT64_C(0xffffffff));
        words[i * 2 + 1] = (unsigned long)((encoded >> 32) & UINT64_C(0xffffffff));
    }

    x_error_code = 0;
    XSetErrorHandler(capture_x_error);
    XRRChangeOutputProperty(display, output, property, XA_INTEGER, 32,
                            PropModeReplace, (const unsigned char *)words,
                            CTM_WORDS);
    XSync(display, False);
    XSetErrorHandler(NULL);

    return x_error_code == 0 ? 0 : -1;
}

static void print_probe(Display *display, const char *name) {
    RROutput output = None;
    RRCrtc crtc = None;
    int shared_crtc = 0;
    int initialized = 0;
    Atom property = XInternAtom(display, CTM_NAME, True);
    double matrix[CTM_COEFFICIENTS];

    if (find_output(display, name, &output, &crtc, &shared_crtc) != 0) {
        printf("{\"available\":false,\"reason\":\"Output is not connected or was not found.\",\"output\":");
        json_string(name);
        printf("}\n");
        return;
    }

    XRRPropertyInfo *property_info = property == None ? NULL :
        XRRQueryOutputProperty(display, output, property);
    if (!property_info) {
        printf("{\"available\":false,\"reason\":\"XRandR does not expose a CTM property for this output.\",\"output\":");
        json_string(name);
        printf(",\"crtc\":%lu,\"shared_crtc\":%s}\n",
               (unsigned long)crtc, shared_crtc ? "true" : "false");
        return;
    }
    if (property_info->immutable) {
        XFree(property_info);
        printf("{\"available\":false,\"reason\":\"The output exposes CTM as a read-only property.\",\"output\":");
        json_string(name);
        printf("}\n");
        return;
    }
    XFree(property_info);

    if (get_ctm(display, output, property, matrix, &initialized) != 0) {
        printf("{\"available\":false,\"reason\":\"The CTM property exists but its current value could not be decoded.\",\"output\":");
        json_string(name);
        printf("}\n");
        return;
    }

    printf("{\"available\":true,\"output\":");
    json_string(name);
    printf(",\"crtc\":%lu,\"shared_crtc\":%s,\"initialized\":%s,\"matrix\":[",
           (unsigned long)crtc, shared_crtc ? "true" : "false",
           initialized ? "true" : "false");
    for (int i = 0; i < CTM_COEFFICIENTS; ++i)
        printf("%s%.12g", i ? "," : "", matrix[i]);
    printf("]}\n");
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "Usage: %s probe OUTPUT | set OUTPUT M00 M01 M02 M10 M11 M12 M20 M21 M22\n", argv[0]);
        return 2;
    }

    Display *display = XOpenDisplay(NULL);
    if (!display) {
        fprintf(stderr, "Cannot open the active X11 display. Wayland color controls are compositor-managed.\n");
        return 3;
    }

    const char *command = argv[1];
    const char *output_name = argv[2];
    if (strcmp(command, "probe") == 0 && argc == 3) {
        print_probe(display, output_name);
        XCloseDisplay(display);
        return 0;
    }

    if (strcmp(command, "set") != 0 || argc != 12) {
        fprintf(stderr, "Invalid CTM helper arguments.\n");
        XCloseDisplay(display);
        return 2;
    }

    RROutput output = None;
    RRCrtc crtc = None;
    int shared_crtc = 0;
    if (find_output(display, output_name, &output, &crtc, &shared_crtc) != 0) {
        fprintf(stderr, "Output '%s' is not connected.\n", output_name);
        XCloseDisplay(display);
        return 4;
    }
    if (shared_crtc) {
        fprintf(stderr, "Output '%s' shares a CRTC with another connected output; CTM changes would affect both.\n", output_name);
        XCloseDisplay(display);
        return 5;
    }

    Atom property = XInternAtom(display, CTM_NAME, True);
    XRRPropertyInfo *property_info = property == None ? NULL :
        XRRQueryOutputProperty(display, output, property);
    if (!property_info) {
        fprintf(stderr, "Output '%s' does not expose a CTM property.\n", output_name);
        XCloseDisplay(display);
        return 6;
    }
    if (property_info->immutable) {
        fprintf(stderr, "Output '%s' exposes CTM as a read-only property.\n", output_name);
        XFree(property_info);
        XCloseDisplay(display);
        return 6;
    }
    XFree(property_info);

    double requested[CTM_COEFFICIENTS];
    for (int i = 0; i < CTM_COEFFICIENTS; ++i) {
        if (parse_double(argv[i + 3], &requested[i]) != 0) {
            fprintf(stderr, "Invalid or out-of-range CTM coefficient at index %d.\n", i);
            XCloseDisplay(display);
            return 2;
        }
    }

    if (set_ctm(display, output, property, requested) != 0) {
        fprintf(stderr, "X server rejected the CTM property update.\n");
        XCloseDisplay(display);
        return 7;
    }

    double verified[CTM_COEFFICIENTS];
    int initialized = 0;
    if (get_ctm(display, output, property, verified, &initialized) != 0) {
        fprintf(stderr, "CTM update was sent but read-back verification failed.\n");
        XCloseDisplay(display);
        return 8;
    }

    for (int i = 0; i < CTM_COEFFICIENTS; ++i) {
        if (fabs(verified[i] - requested[i]) > (1.0 / 4294967296.0) * 2.0) {
            fprintf(stderr, "CTM update read-back differs at coefficient %d.\n", i);
            XCloseDisplay(display);
            return 8;
        }
    }

    printf("{\"applied\":true,\"output\":");
    json_string(output_name);
    printf(",\"crtc\":%lu}\n", (unsigned long)crtc);
    XCloseDisplay(display);
    return 0;
}
