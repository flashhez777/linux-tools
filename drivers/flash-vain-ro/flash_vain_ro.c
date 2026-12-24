// SPDX-License-Identifier: GPL-2.0-only
/*
 * FLASH VAIN read-only CPU telemetry driver.
 *
 * This is an independent Linux implementation. It deliberately exposes one
 * fixed, read-only snapshot format. No caller-supplied MSR number, PCI address,
 * port number or physical address is accepted.
 */
#include <linux/capability.h>
#include <linux/cpu.h>
#include <linux/errno.h>
#include <linux/fs.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/seq_file.h>
#include <linux/smp.h>
#include <linux/string.h>
#include <linux/types.h>

#include <asm/msr.h>

#define FLASH_DRIVER_VERSION "1.0.0"

#define MSR_IA32_MPERF 0x000000E7U
#define MSR_IA32_APERF 0x000000E8U
#define FLASH_MSR_INTEL_THERM_STATUS 0x0000019CU
#define FLASH_MSR_AMD_MPERF 0xC00000E7U
#define FLASH_MSR_AMD_APERF 0xC00000E8U

struct flash_msr_request {
    u32 address;
    u64 value;
    int status;
};

struct flash_cpu_identity {
    char vendor[13];
    u32 family;
    u32 model;
    u32 stepping;
};

static void flash_cpuid(u32 leaf, u32 *eax, u32 *ebx, u32 *ecx, u32 *edx)
{
    asm volatile("cpuid"
                 : "=a" (*eax), "=b" (*ebx), "=c" (*ecx), "=d" (*edx)
                 : "a" (leaf), "c" (0));
}

static bool flash_cpu_has_msr(void)
{
    u32 eax = 0, ebx = 0, ecx = 0, edx = 0;

    flash_cpuid(1, &eax, &ebx, &ecx, &edx);
    return (edx & (1U << 5)) != 0;
}

static void flash_get_cpu_identity(struct flash_cpu_identity *identity)
{
    u32 eax = 0, ebx = 0, ecx = 0, edx = 0;
    u32 signature;
    u32 base_family, extended_family, base_model, extended_model;

    memset(identity, 0, sizeof(*identity));
    flash_cpuid(0, &eax, &ebx, &ecx, &edx);
    memcpy(identity->vendor, &ebx, sizeof(ebx));
    memcpy(identity->vendor + 4, &edx, sizeof(edx));
    memcpy(identity->vendor + 8, &ecx, sizeof(ecx));
    identity->vendor[12] = '\0';

    flash_cpuid(1, &eax, &ebx, &ecx, &edx);
    signature = eax;
    base_family = (signature >> 8) & 0x0fU;
    extended_family = (signature >> 20) & 0xffU;
    base_model = (signature >> 4) & 0x0fU;
    extended_model = (signature >> 16) & 0x0fU;

    identity->family = base_family;
    if (base_family == 0x0fU)
        identity->family += extended_family;

    identity->model = base_model;
    if (base_family == 0x06U || base_family == 0x0fU)
        identity->model |= extended_model << 4;

    identity->stepping = signature & 0x0fU;
}

/* This callback runs on the target logical CPU, where the register is local. */
static void flash_read_msr_callback(void *data)
{
    struct flash_msr_request *request = data;

    request->status = rdmsrq_safe(request->address, &request->value);
}

static int flash_read_msr_on_cpu(unsigned int cpu, u32 address, u64 *value)
{
    struct flash_msr_request request = {
        .address = address,
        .value = 0,
        .status = -EIO,
    };
    int result;

    result = smp_call_function_single(cpu, flash_read_msr_callback, &request, 1);
    if (result)
        return result;
    if (request.status)
        return request.status;

    *value = request.value;
    return 0;
}

static void flash_print_reading(struct seq_file *sequence, const char *name,
                                int status, u64 value)
{
    if (status)
        seq_printf(sequence, " %s=unavailable(%d)", name, status);
    else
        seq_printf(sequence, " %s=0x%016llx", name,
                   (unsigned long long)value);
}

static int flash_show_snapshot(struct seq_file *sequence, void *unused)
{
    struct flash_cpu_identity identity;
    unsigned int cpu;
    u32 aperf_address, mperf_address;
    bool intel;
    bool amd;

    (void)unused;
    flash_get_cpu_identity(&identity);
    intel = strcmp(identity.vendor, "GenuineIntel") == 0;
    amd = strcmp(identity.vendor, "AuthenticAMD") == 0;

    seq_printf(sequence, "format=flash-vain-ro/%s\n", FLASH_DRIVER_VERSION);
    seq_printf(sequence, "vendor=%s family=%u model=%u stepping=%u\n",
               identity.vendor, identity.family, identity.model,
               identity.stepping);

    if (!intel && !amd) {
        seq_puts(sequence, "status=unsupported_cpu_vendor\n");
        return 0;
    }

    if (intel) {
        aperf_address = MSR_IA32_APERF;
        mperf_address = MSR_IA32_MPERF;
    } else {
        aperf_address = FLASH_MSR_AMD_APERF;
        mperf_address = FLASH_MSR_AMD_MPERF;
    }

    seq_puts(sequence, "registers=allowlisted_read_only\n");
    cpus_read_lock();
    for_each_online_cpu(cpu) {
        u64 aperf = 0, mperf = 0, thermal = 0;
        int aperf_status, mperf_status, thermal_status = -EOPNOTSUPP;

        aperf_status = flash_read_msr_on_cpu(cpu, aperf_address, &aperf);
        mperf_status = flash_read_msr_on_cpu(cpu, mperf_address, &mperf);

        seq_printf(sequence, "cpu=%u", cpu);
        flash_print_reading(sequence, "aperf", aperf_status, aperf);
        flash_print_reading(sequence, "mperf", mperf_status, mperf);

        if (intel) {
            thermal_status = flash_read_msr_on_cpu(
                cpu, FLASH_MSR_INTEL_THERM_STATUS, &thermal);
            flash_print_reading(sequence, "thermal_status",
                                thermal_status, thermal);
        } else {
            seq_puts(sequence, " thermal_status=not_applicable");
        }
        seq_putc(sequence, '\n');
    }
    cpus_read_unlock();

    seq_puts(sequence, "access=read_only\n");
    return 0;
}

static int flash_open(struct inode *inode, struct file *file)
{
    (void)inode;
    if (!capable(CAP_SYS_RAWIO))
        return -EPERM;
    return single_open(file, flash_show_snapshot, NULL);
}

static const struct file_operations flash_file_operations = {
    .owner = THIS_MODULE,
    .open = flash_open,
    .read = seq_read,
    .llseek = seq_lseek,
    .release = single_release,
};

static struct miscdevice flash_device = {
    .minor = MISC_DYNAMIC_MINOR,
    .name = "flash-vain-ro",
    .fops = &flash_file_operations,
    .mode = 0400,
};

static int __init flash_vain_ro_init(void)
{
    if (!flash_cpu_has_msr())
        return -EOPNOTSUPP;
    return misc_register(&flash_device);
}

static void __exit flash_vain_ro_exit(void)
{
    misc_deregister(&flash_device);
}

module_init(flash_vain_ro_init);
module_exit(flash_vain_ro_exit);

MODULE_AUTHOR("FLASH Linux Tools");
MODULE_DESCRIPTION("Fixed allow-list, read-only per-CPU MSR telemetry for FLASH VAIN Viewer");
MODULE_LICENSE("GPL");
MODULE_VERSION(FLASH_DRIVER_VERSION);
