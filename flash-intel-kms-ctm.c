/*
 * FLASH privileged KMS CTM bridge.
 *
 * Uses the standard DRM CRTC CTM blob property through atomic KMS. It is an
 * optional fallback only when this process can legitimately become DRM
 * master. It never steals display ownership: drmSetMaster fails while a
 * compositor or X server owns the device, and that condition is reported.
 *
 * Matrix coefficients use the kernel's S31.32 sign-magnitude representation.
 */
#define _GNU_SOURCE
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

#define CTM_COEFFICIENTS 9
#define CTM_SIGN_BIT (UINT64_C(1) << 63)
#define CTM_MAGNITUDE_MASK (CTM_SIGN_BIT - UINT64_C(1))
#define CTM_MAX_ABS 4.0

struct target {
    uint32_t connector_id;
    uint32_t crtc_id;
    uint32_t property_id;
    uint64_t blob_id;
    int shared_crtc;
};

static int parse_double(const char *text, double *value) {
    char *end = NULL;
    errno = 0;
    double parsed = strtod(text, &end);
    if (errno || end == text || *end != '\0' || !isfinite(parsed) ||
        fabs(parsed) > CTM_MAX_ABS) return -1;
    *value = parsed;
    return 0;
}

static uint64_t encode_s31_32(double value) {
    uint64_t magnitude = (uint64_t)llround(fabs(value) * 4294967296.0);
    return value < 0.0 ? magnitude | CTM_SIGN_BIT : magnitude;
}

static double decode_s31_32(uint64_t value) {
    double magnitude = (double)(value & CTM_MAGNITUDE_MASK) / 4294967296.0;
    return (value & CTM_SIGN_BIT) ? -magnitude : magnitude;
}

static const char *connector_prefix(uint32_t type) {
    switch (type) {
        case DRM_MODE_CONNECTOR_VGA: return "VGA";
        case DRM_MODE_CONNECTOR_DVII: return "DVI-I";
        case DRM_MODE_CONNECTOR_DVID: return "DVI-D";
        case DRM_MODE_CONNECTOR_DVIA: return "DVI-A";
        case DRM_MODE_CONNECTOR_LVDS: return "LVDS";
        case DRM_MODE_CONNECTOR_HDMIA: return "HDMI-A";
        case DRM_MODE_CONNECTOR_HDMIB: return "HDMI-B";
        case DRM_MODE_CONNECTOR_DisplayPort: return "DP";
        case DRM_MODE_CONNECTOR_eDP: return "eDP";
        case DRM_MODE_CONNECTOR_VIRTUAL: return "Virtual";
        case DRM_MODE_CONNECTOR_DSI: return "DSI";
#ifdef DRM_MODE_CONNECTOR_USB
        case DRM_MODE_CONNECTOR_USB: return "USB";
#endif
        default: return NULL;
    }
}

static int connector_matches(const char *requested, int card_index,
                             const drmModeConnector *connector) {
    const char *prefix = connector_prefix(connector->connector_type);
    if (!prefix) return 0;
    char expected[96];
    int length = snprintf(expected, sizeof(expected), "card%d-%s-%u",
                          card_index, prefix, connector->connector_type_id);
    return length > 0 && (size_t)length < sizeof(expected) &&
           strcmp(requested, expected) == 0;
}

static int acquire_master(int fd, int *release_after) {
    *release_after = 0;
    if (drmIsMaster(fd) == 1) return 0;
    if (drmSetMaster(fd) != 0) {
        fprintf(stderr,
                "DRM master is held by the active display server/compositor; "
                "FLASH will not override display ownership (%s).\n",
                strerror(errno));
        return -1;
    }
    *release_after = 1;
    return 0;
}

static int find_target(int fd, int card_index, const char *connector_name,
                       struct target *target, char *reason, size_t reason_size) {
    drmModeRes *resources = drmModeGetResources(fd);
    if (!resources) {
        snprintf(reason, reason_size, "DRM resources are unavailable: %s", strerror(errno));
        return -1;
    }

    drmModeConnector *selected = NULL;
    for (int i = 0; i < resources->count_connectors; ++i) {
        drmModeConnector *connector = drmModeGetConnector(fd, resources->connectors[i]);
        if (!connector) continue;
        if (connector->connection == DRM_MODE_CONNECTED &&
            connector_matches(connector_name, card_index, connector)) {
            selected = connector;
            break;
        }
        drmModeFreeConnector(connector);
    }
    if (!selected) {
        drmModeFreeResources(resources);
        snprintf(reason, reason_size,
                 "Connected DRM connector '%s' was not found on card%d.",
                 connector_name, card_index);
        return -1;
    }

    uint32_t crtc_id = 0;
    if (selected->encoder_id) {
        drmModeEncoder *encoder = drmModeGetEncoder(fd, selected->encoder_id);
        if (encoder) {
            crtc_id = encoder->crtc_id;
            drmModeFreeEncoder(encoder);
        }
    }
    if (!crtc_id) {
        drmModeFreeConnector(selected);
        drmModeFreeResources(resources);
        snprintf(reason, reason_size,
                 "Connector '%s' is not currently attached to an active CRTC.",
                 connector_name);
        return -1;
    }

    int shared = 0;
    for (int i = 0; i < resources->count_connectors; ++i) {
        drmModeConnector *other = drmModeGetConnector(fd, resources->connectors[i]);
        if (!other) continue;
        if (other->connector_id != selected->connector_id &&
            other->connection == DRM_MODE_CONNECTED && other->encoder_id) {
            drmModeEncoder *encoder = drmModeGetEncoder(fd, other->encoder_id);
            if (encoder) {
                if (encoder->crtc_id == crtc_id) shared = 1;
                drmModeFreeEncoder(encoder);
            }
        }
        drmModeFreeConnector(other);
    }
    uint32_t selected_id = selected->connector_id;
    drmModeFreeConnector(selected);
    drmModeFreeResources(resources);

    if (shared) {
        snprintf(reason, reason_size,
                 "Connector '%s' shares a CRTC with another connected output; "
                 "a per-output CTM change is unsafe.", connector_name);
        return -1;
    }

    drmModeObjectProperties *properties =
        drmModeObjectGetProperties(fd, crtc_id, DRM_MODE_OBJECT_CRTC);
    if (!properties) {
        snprintf(reason, reason_size, "CRTC properties are unavailable.");
        return -1;
    }

    uint32_t ctm_property = 0;
    uint64_t blob_id = 0;
    for (uint32_t i = 0; i < properties->count_props; ++i) {
        drmModePropertyRes *property = drmModeGetProperty(fd, properties->props[i]);
        if (!property) continue;
        if (strcmp(property->name, "CTM") == 0) {
            if (!(property->flags & DRM_MODE_PROP_BLOB) ||
                (property->flags & DRM_MODE_PROP_IMMUTABLE)) {
                drmModeFreeProperty(property);
                drmModeFreeObjectProperties(properties);
                snprintf(reason, reason_size, "The CRTC CTM property is not writable.");
                return -1;
            }
            ctm_property = property->prop_id;
            blob_id = properties->prop_values[i];
        }
        drmModeFreeProperty(property);
    }
    drmModeFreeObjectProperties(properties);
    if (!ctm_property) {
        snprintf(reason, reason_size,
                 "The active DRM driver does not expose a writable CRTC CTM property.");
        return -1;
    }

    target->connector_id = selected_id;
    target->crtc_id = crtc_id;
    target->property_id = ctm_property;
    target->blob_id = blob_id;
    target->shared_crtc = shared;
    return 0;
}

static int read_matrix(int fd, uint64_t blob_id, double matrix[CTM_COEFFICIENTS]) {
    if (!blob_id) {
        for (int i = 0; i < CTM_COEFFICIENTS; ++i)
            matrix[i] = (i % 4 == 0) ? 1.0 : 0.0;
        return 0;
    }
    drmModePropertyBlobRes *blob = drmModeGetPropertyBlob(fd, (uint32_t)blob_id);
    if (!blob || blob->length != sizeof(uint64_t) * CTM_COEFFICIENTS) {
        if (blob) drmModeFreePropertyBlob(blob);
        return -1;
    }
    const uint64_t *values = (const uint64_t *)blob->data;
    for (int i = 0; i < CTM_COEFFICIENTS; ++i)
        matrix[i] = decode_s31_32(values[i]);
    drmModeFreePropertyBlob(blob);
    return 0;
}

static int atomic_set_blob(int fd, const struct target *target, uint64_t blob_id,
                           uint32_t flags) {
    drmModeAtomicReq *request = drmModeAtomicAlloc();
    if (!request) return -1;
    int added = drmModeAtomicAddProperty(
        request, target->crtc_id, target->property_id, blob_id
    );
    int result = added < 0 ? -1 : drmModeAtomicCommit(fd, request, flags, NULL);
    drmModeAtomicFree(request);
    return result;
}

static void print_unavailable(const char *connector, const char *reason) {
    printf("{\"available\":false,\"connector\":\"%s\",\"reason\":\"%s\"}\n",
           connector, reason);
}

static int valid_connector_token(const char *value) {
    if (!value) return 0;
    size_t length = strlen(value);
    if (length == 0 || length > 96) return 0;
    for (const unsigned char *p = (const unsigned char *)value; *p; ++p) {
        int alpha = (*p >= 'A' && *p <= 'Z') || (*p >= 'a' && *p <= 'z');
        int digit = *p >= '0' && *p <= '9';
        if (!alpha && !digit && *p != '-' && *p != '_' && *p != '.' && *p != ':')
            return 0;
    }
    return 1;
}

static int open_card(const char *card, int *card_index) {
    int index = -1;
    char extra = '\0';
    if (sscanf(card, "card%d%c", &index, &extra) != 1 || index < 0 || index > 63)
        return -1;
    char path[64];
    int length = snprintf(path, sizeof(path), "/dev/dri/card%d", index);
    if (length <= 0 || (size_t)length >= sizeof(path)) return -1;
    int fd = open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return -1;
    *card_index = index;
    return fd;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--version") == 0) {
        puts("FLASH-KMS-CTM-1");
        return 0;
    }
    if (geteuid() != 0) {
        fprintf(stderr, "The fixed FLASH KMS CTM helper must run through administrator authorization.\n");
        return 2;
    }
    if (argc < 4 || (strcmp(argv[1], "probe") != 0 && strcmp(argv[1], "set") != 0)) {
        fprintf(stderr,
                "Usage: %s probe CARD CONNECTOR | set CARD CONNECTOR M00 M01 M02 M10 M11 M12 M20 M21 M22\n",
                argv[0]);
        return 2;
    }
    const int is_set = strcmp(argv[1], "set") == 0;
    if ((is_set && argc != 13) || (!is_set && argc != 4)) return 2;
    if (!valid_connector_token(argv[3])) {
        fprintf(stderr, "Invalid DRM connector identifier.\\n");
        return 2;
    }

    int card_index = -1;
    int fd = open_card(argv[2], &card_index);
    if (fd < 0) {
        fprintf(stderr, "Cannot open the selected DRM card: %s\n", strerror(errno));
        return 3;
    }
    if (drmSetClientCap(fd, DRM_CLIENT_CAP_ATOMIC, 1) != 0) {
        fprintf(stderr, "The selected DRM driver does not support atomic KMS CTM properties.\n");
        close(fd);
        return 4;
    }

    int release_master = 0;
    if (acquire_master(fd, &release_master) != 0) {
        close(fd);
        return 5;
    }

    struct target target = {0};
    char reason[512] = {0};
    if (find_target(fd, card_index, argv[3], &target, reason, sizeof(reason)) != 0) {
        if (!is_set) print_unavailable(argv[3], reason);
        else fprintf(stderr, "%s\n", reason);
        if (release_master) drmDropMaster(fd);
        close(fd);
        return is_set ? 6 : 0;
    }

    if (!is_set) {
        double matrix[CTM_COEFFICIENTS];
        if (read_matrix(fd, target.blob_id, matrix) != 0) {
            print_unavailable(argv[3], "The current CRTC CTM blob could not be decoded.");
        } else {
            printf("{\"available\":true,\"connector\":\"%s\",\"crtc_id\":%u,\"matrix\":[",
                   argv[3], target.crtc_id);
            for (int i = 0; i < CTM_COEFFICIENTS; ++i)
                printf("%s%.12g", i ? "," : "", matrix[i]);
            printf("]}\n");
        }
        if (release_master) drmDropMaster(fd);
        close(fd);
        return 0;
    }

    uint64_t requested[CTM_COEFFICIENTS];
    for (int i = 0; i < CTM_COEFFICIENTS; ++i) {
        double value = 0.0;
        if (parse_double(argv[i + 4], &value) != 0) {
            fprintf(stderr, "Invalid or out-of-range CTM coefficient at index %d.\n", i);
            if (release_master) drmDropMaster(fd);
            close(fd);
            return 2;
        }
        requested[i] = encode_s31_32(value);
    }

    uint32_t new_blob = 0;
    if (drmModeCreatePropertyBlob(fd, requested, sizeof(requested), &new_blob) != 0) {
        fprintf(stderr, "Could not create the requested DRM CTM blob: %s\n", strerror(errno));
        if (release_master) drmDropMaster(fd);
        close(fd);
        return 7;
    }

    if (atomic_set_blob(fd, &target, new_blob, DRM_MODE_ATOMIC_TEST_ONLY) != 0 ||
        atomic_set_blob(fd, &target, new_blob, 0) != 0) {
        fprintf(stderr, "The DRM driver rejected the CTM atomic test/commit: %s\n", strerror(errno));
        drmModeDestroyPropertyBlob(fd, new_blob);
        if (release_master) drmDropMaster(fd);
        close(fd);
        return 8;
    }

    double verified[CTM_COEFFICIENTS];
    int valid = read_matrix(fd, new_blob, verified) == 0;
    /* The blob payload is read back above; the property itself is then queried
       to ensure the CRTC retained the newly-created blob ID. */
    drmModeObjectProperties *properties =
        drmModeObjectGetProperties(fd, target.crtc_id, DRM_MODE_OBJECT_CRTC);
    uint64_t active_blob = UINT64_MAX;
    if (properties) {
        for (uint32_t i = 0; i < properties->count_props; ++i)
            if (properties->props[i] == target.property_id)
                active_blob = properties->prop_values[i];
        drmModeFreeObjectProperties(properties);
    }
    valid = valid && active_blob == new_blob;
    if (!valid) {
        if (atomic_set_blob(fd, &target, target.blob_id, 0) != 0) {
            fprintf(stderr, "CTM read-back failed and the previous CTM could not be restored.\n");
            drmModeDestroyPropertyBlob(fd, new_blob);
            if (release_master) drmDropMaster(fd);
            close(fd);
            return 9;
        }
        fprintf(stderr, "The CRTC did not retain the requested CTM; previous value was restored.\n");
        drmModeDestroyPropertyBlob(fd, new_blob);
        if (release_master) drmDropMaster(fd);
        close(fd);
        return 10;
    }

    printf("{\"applied\":true,\"connector\":\"%s\",\"crtc_id\":%u}\n",
           argv[3], target.crtc_id);
    drmModeDestroyPropertyBlob(fd, new_blob);
    if (release_master) drmDropMaster(fd);
    close(fd);
    return 0;
}
