"""Platform selection for separately generated native BendHub packages."""
import platform
import sys

LINUX = 'linux-x86_64'
LINUX_ARM64 = 'linux-arm64'
MAC = 'macos-arm64'
MAC_X64 = 'macos-x86_64'
TARGETS = (LINUX, LINUX_ARM64, MAC, MAC_X64)


def host():
    machine = platform.machine().lower()
    system = {'darwin': 'macos', 'linux': 'linux'}.get(sys.platform)
    arch = {'arm64': 'arm64', 'aarch64': 'arm64', 'x86_64': 'x86_64'}.get(machine)
    target = f'{system}-{arch}'
    if target not in TARGETS:
        raise ValueError(f'No native Qt package backend for {sys.platform}/{machine}')
    return target


def is_macos(target):
    return target in (MAC, MAC_X64)


def directory(profile_name, target):
    return profile_name if target == LINUX else f'{profile_name}-{target}'


def render_readme(template, target, package_id):
    labels = {LINUX: 'Linux x86-64', LINUX_ARM64: 'Linux ARM64',
              MAC: 'macOS Apple Silicon', MAC_X64: 'macOS Intel'}
    cache = '~/Library/Caches/bend-qt' if is_macos(target) else '~/.cache/bend-qt'
    return template.read_text().replace('@TARGET@', labels[target]).replace(
        '@DEFAULT_CACHE@', cache).replace('@PACKAGE_ID@', package_id)


def qt_kit(target):
    if is_macos(target):
        return 'macos'
    return 'gcc_arm64' if target == LINUX_ARM64 else 'gcc_64'


def configure(args, root, cache):
    native = host()
    if args.target is None:
        args.target = native
    if args.target != native:
        raise ValueError(f'Generate {args.target} on a matching native runner (this runner is {native})')
    target = args.target
    default_dir = directory(args.profile.name, target) if target != LINUX else 'qt612'
    args.work = args.work or root / 'build' / default_dir
    args.output = args.output or root / 'packages' / default_dir
    # Keep the canonical package and build trees isolated, including when a
    # maintainer supplies an explicit path through a symlink.
    for path in (args.output, args.work):
        resolved = path.resolve()
        if resolved.is_relative_to(root / 'packages'):
            parts = resolved.relative_to(root / 'packages').parts
            owner = next((t for t in TARGETS if parts and parts[0].endswith('-' + t)), LINUX)
            if not parts or owner != target:
                raise ValueError(f'{path} is not a {target} package directory')
        for other in TARGETS:
            if other != target and resolved.is_relative_to(root / 'build' / directory('qt612', other)):
                raise ValueError(f'{path} is reserved for the {other} build')
    args.qt_prefix = args.qt_prefix or cache / 'Qt/6.12.0' / qt_kit(target)
    args.extractor = args.extractor or cache / directory('build', target) / 'bend-qt-extract'
    args.cxx = args.cxx or ('clang++' if is_macos(target) else 'clang++-19')


def name_lock(profile, target):
    from overload_names import NameLock
    common = profile / 'names.lock.json'
    if target == LINUX:
        return NameLock.load(common)
    destination = profile / target / 'names.lock.json'
    lock = NameLock.load(destination if destination.exists() else common)
    lock.path = destination
    return lock
