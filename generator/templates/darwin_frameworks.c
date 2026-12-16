// Each retained module preloads its frameworks from the same runtime.
// These helpers are shared by all the foreign C bodies in a Bend executable.
#ifndef BQT_DARWIN_FRAMEWORKS
#define BQT_DARWIN_FRAMEWORKS
#if defined(__APPLE__)
#include <TargetConditionals.h>
#endif
#if !defined(__APPLE__) || !defined(@MACOS_ARCH_MACRO@) || !TARGET_OS_OSX || defined(BEND_CUDA) || defined(BEND_METAL)
#error "This Bend Qt package requires a native macOS @MACOS_ARCH@ CPU build"
#endif
#include <dlfcn.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void *bqt_darwin_core_handle;
static char bqt_darwin_framework_dir[PATH_MAX];
static char bqt_darwin_runtime_root[PATH_MAX];
static const char *bqt_darwin_bundle_prefix;

// Qt frameworks share weak C++ definitions (including metatype singletons).
// dyld excludes RTLD_LOCAL images when coalescing those definitions. RTLD_FIRST
// still limits explicit handle lookups to the requested image.
static void *bqt_darwin_open_framework(const char *path) {
    return dlopen(path, RTLD_NOW | RTLD_GLOBAL | RTLD_FIRST);
}

// dyld can reuse an already-loaded install name, including when a framework
// was loaded through a different path. Check before loading another copy and
// again afterwards to catch a framework search override.
static const char *bqt_darwin_check_image(const char *relative, const char *path) {
    const char *framework = strchr(relative, '/');
    if (!framework) return "Invalid Qt framework name";
    size_t name_size = (size_t)(framework - relative);
    char requested[PATH_MAX];
    if (!realpath(path, requested)) return "The selected Qt installation is missing a required framework";
    for (uint32_t i = 0, count = _dyld_image_count(); i < count; ++i) {
        const char *image = _dyld_get_image_name(i);
        if (!image) continue;
        const char *leaf = strrchr(image, '/');
        if (!leaf || strcmp(leaf, strrchr(relative, '/'))) continue;
        const char *part = image;
        while ((part = strchr(part, '/'))) {
            ++part;
            if (strncmp(part, relative, name_size) || part[name_size] != '/') continue;
            char loaded[PATH_MAX];
            if (!realpath(image, loaded) || strcmp(loaded, requested))
                return "A different copy of a selected Qt framework is already loaded";
            break;
        }
    }
    return NULL;
}

static const char *bqt_darwin_core(void **library) {
    if (!bqt_darwin_core_handle) {
        const char *root = bqt_darwin_bundle_prefix ? bqt_darwin_bundle_prefix : getenv("BEND_QT_RUNTIME");
        const char *relative = "QtCore.framework/Versions/A/QtCore";
        char path[PATH_MAX];
        int length;
        if (root && *root) {
            if (root[0] != '/') return "BEND_QT_RUNTIME must be an absolute Qt installation prefix";
            length = snprintf(path, sizeof path, "%s/lib/%s", root, relative);
        } else {
            length = snprintf(path, sizeof path, "@rpath/%s", relative);
        }
        if (length < 0 || (size_t)length >= sizeof path) return "Qt framework path is too long";
        if (root && *root) {
            const char *error = bqt_darwin_check_image(relative, path);
            if (error) return error;
        }
        void *core = bqt_darwin_open_framework(path);
        if (!core && (!root || !*root)) core = bqt_darwin_open_framework(relative);
        if (!core) return dlerror();

        // Discover the actual framework directory even when dyld found QtCore
        // through a run path. Optional modules can then use absolute paths.
        void *version = dlsym(core, "qVersion");
        Dl_info info;
        char resolved[PATH_MAX];
        if (!version || !dladdr(version, &info) || !realpath(info.dli_fname, resolved)) {
            dlclose(core);
            return "Cannot locate the selected QtCore framework";
        }
        if (root && *root) {
            char requested[PATH_MAX];
            if (!realpath(path, requested) || strcmp(requested, resolved)) {
                dlclose(core);
                return "The loaded QtCore framework is outside the selected runtime";
            }
            if (!realpath(root, bqt_darwin_runtime_root)) {
                dlclose(core);
                return "Cannot resolve the selected Qt runtime";
            }
        }
        const char suffix[] = "/QtCore.framework/";
        char *component = resolved;
        char *last = NULL;
        while ((component = strstr(component, suffix))) {
            last = component;
            component += sizeof suffix - 1;
        }
        if (!last) { dlclose(core); return "Expected an installed QtCore framework"; }
        *last = '\0';
        // A discoverable Qt kit can also provide plugin and QML paths. An
        // app's Contents/Frameworks follows Qt's normal macOS bundle layout.
        if (!*bqt_darwin_runtime_root) {
            const char *leaf = strrchr(resolved, '/');
            if (leaf && !strcmp(leaf, "/lib")) {
                size_t size = (size_t)(leaf - resolved);
                memcpy(bqt_darwin_runtime_root, resolved, size);
                bqt_darwin_runtime_root[size] = '\0';
            }
        }
        strcpy(bqt_darwin_framework_dir, resolved);
        bqt_darwin_core_handle = core;
    }
    *library = bqt_darwin_core_handle;
    return NULL;
}

static const char *bqt_darwin_load_frameworks(const char *const *names) {
    void *core;
    const char *error = bqt_darwin_core(&core);
    if (error) return error;
    for (; *names; ++names) {
        char path[PATH_MAX];
        int length = snprintf(path, sizeof path, "%s/%s", bqt_darwin_framework_dir, *names);
        if (length < 0 || (size_t)length >= sizeof path) return "Qt framework path is too long";
        error = bqt_darwin_check_image(*names, path);
        if (error) return error;
        if (!bqt_darwin_open_framework(path)) return dlerror();
        error = bqt_darwin_check_image(*names, path);
        if (error) return error;
    }
    return NULL;
}
#endif
