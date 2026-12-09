// The bundled Qt runtime is selected before the embedded binding payload.
#ifdef BQT_DARWIN_TEMPLATE
// @DARWIN_FRAMEWORKS@
#else // BQT_DARWIN_TEMPLATE
#include <link.h>
#endif // BQT_DARWIN_TEMPLATE

static const char *const bqt_runtime_preload[] = {
// @PRELOAD@
    NULL
};
static const char *const bqt_runtime_modules[] = {
// @MODULES@
};
static char bqt_runtime_error[PATH_MAX + 256];
static char bqt_runtime_root[PATH_MAX];

static int bqt_runtime_foreign_image(const char *image) {
    const char *name = strrchr(image, '/');
    name = name ? name + 1 : image;
#ifdef BQT_DARWIN_TEMPLATE
    // macOS ships libicucore in the system shared cache. Qt frameworks
    // and any Qt-supplied ICU dylibs must all come from the selected root.
    if (!(strstr(image, ".framework/") && !strncmp(name, "Qt", 2)) &&
        (strncmp(name, "libicu", 6) || !strncmp(image, "/usr/lib/", 9))) return 0;
#else // BQT_DARWIN_TEMPLATE
    if (strncmp(name, "libQt6", 6) && strncmp(name, "libicu", 6)) return 0;
#endif // BQT_DARWIN_TEMPLATE
    char real[PATH_MAX];
    size_t root_size = strlen(bqt_runtime_root);
    if (!realpath(image, real) || strncmp(real, bqt_runtime_root, root_size)
            || real[root_size] != '/') {
        snprintf(bqt_runtime_error, sizeof bqt_runtime_error,
                 "A different Qt/ICU runtime is already loaded: %s", image);
        return 1;
    }
    return 0;
}

#ifdef BQT_DARWIN_TEMPLATE
static int bqt_runtime_conflict(void) {
    for (uint32_t i = 0, count = _dyld_image_count(); i < count; ++i) {
        const char *image = _dyld_get_image_name(i);
        if (image && bqt_runtime_foreign_image(image)) return 1;
    }
    return 0;
}
static void *bqt_runtime_open(const char *path) {
    if (strstr(path, ".framework/")) return bqt_darwin_open_framework(path);
    return dlopen(path, RTLD_NOW | RTLD_LOCAL | RTLD_FIRST);
}
#else // BQT_DARWIN_TEMPLATE
static int bqt_runtime_check_loaded(struct dl_phdr_info *info, size_t size, void *context) {
    (void)size; (void)context;
    return bqt_runtime_foreign_image(info->dlpi_name);
}
static int bqt_runtime_conflict(void) {
    return dl_iterate_phdr(bqt_runtime_check_loaded, NULL);
}
static void *bqt_runtime_open(const char *path) {
    return dlopen(path, RTLD_NOW | RTLD_LOCAL);
}
#endif // BQT_DARWIN_TEMPLATE

static const char *bqt_runtime_path(char *path, size_t capacity, const char *relative) {
    if (snprintf(path, capacity, "%s/%s", bqt_bundle_root, relative) >= (int)capacity)
        return "Bundled Qt path is too long";
    return NULL;
}

static const char *bqt_runtime_prepare(void) {
    const char *error = bqt_bundle_materialize();
    if (error) return error;
    if (getenv("BEND_QT_LIBRARY"))
        return "BEND_QT_LIBRARY cannot replace a bundled runtime; use BEND_QT_RUNTIME with a complete matching Qt installation";
    char path[PATH_MAX];
    if (!realpath(bqt_bundle_root, bqt_runtime_root)) return "Cannot resolve the selected Qt runtime";
#ifdef BQT_DARWIN_TEMPLATE
    bqt_darwin_bundle_prefix = bqt_runtime_root;
#endif // BQT_DARWIN_TEMPLATE
    if (bqt_runtime_conflict()) return bqt_runtime_error;
    // The root is also passed to the native Qt startup, which registers an
    // internal qt.conf resource before constructing QApplication.
    const char *const variables[][2] = {
        {"QT_PLUGIN_PATH", "plugins"}, {"QT_QPA_PLATFORM_PLUGIN_PATH", "plugins/platforms"},
        {"QML_IMPORT_PATH", "qml"}, {"QML2_IMPORT_PATH", "qml"},
#ifdef BQT_DARWIN_TEMPLATE
        // @WEBENGINE_PATHS@
#else // BQT_DARWIN_TEMPLATE
        {"QTWEBENGINEPROCESS_PATH", "libexec/QtWebEngineProcess"},
        {"QTWEBENGINE_RESOURCES_PATH", "resources"},
        {"QTWEBENGINE_LOCALES_PATH", "translations/qtwebengine_locales"}
#endif // BQT_DARWIN_TEMPLATE
    };
    for (size_t i = 0; i < sizeof variables / sizeof *variables; ++i) {
        if ((error = bqt_runtime_path(path, sizeof path, variables[i][1]))) return error;
        if (setenv(variables[i][0], path, 1)) return "Cannot set bundled Qt runtime paths";
    }
#ifdef BQT_DARWIN_TEMPLATE
    // Frameworks and nested helpers retain the kit's relative LC_RPATHs.
#else // BQT_DARWIN_TEMPLATE
    // Child processes, including QtWebEngineProcess, need their own runtime
    // search path at exec time. Keep OS driver/backend libraries available.
    const char *previous = getenv("LD_LIBRARY_PATH");
    size_t capacity = strlen(bqt_bundle_root) + (previous ? strlen(previous) : 0) + 7;
    char *search = malloc(capacity);
    if (!search) return "Cannot allocate the Qt child-process library path";
    snprintf(search, capacity, "%s/lib%s%s", bqt_bundle_root, previous && *previous ? ":" : "", previous ? previous : "");
    int failed = setenv("LD_LIBRARY_PATH", search, 1); free(search);
    if (failed) return "Cannot set the Qt child-process library path";
#endif // BQT_DARWIN_TEMPLATE
    for (size_t i = 0; bqt_runtime_preload[i]; ++i) {
        if (!bqt_bundle_contains(bqt_runtime_preload[i])) continue;
        if ((error = bqt_runtime_path(path, sizeof path, bqt_runtime_preload[i]))) return error;
        if (!bqt_runtime_open(path)) return dlerror();
    }
    if (bqt_runtime_conflict()) return bqt_runtime_error;
    return NULL;
}

static const char *bqt_runtime_load_modules(void **libraries) {
    char path[PATH_MAX];
    for (size_t i = 0; i < sizeof bqt_runtime_modules / sizeof *bqt_runtime_modules; ++i) {
        const char *error = bqt_runtime_path(path, sizeof path, bqt_runtime_modules[i]);
        if (error) return error;
        libraries[i] = bqt_runtime_open(path);
        if (!libraries[i]) return dlerror();
    }
    return NULL;
}
