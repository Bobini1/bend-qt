"""Platform selection for separately generated native BendHub packages."""
import json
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
    """Seed each CPU from the reviewed API, never a previous target build."""
    from overload_names import NameLock
    lock = NameLock.load(profile / 'names.lock.json')
    delta = profile / (target.split('-')[0] + '.names.json')
    if delta.exists():
        data = json.loads(delta.read_text())
        for owner in data['absent_owners']:
            del lock.names[owner]
        for owner, key, name, shape in data['additional_names']:
            if key in lock.names.setdefault(owner, {}):
                raise ValueError(f'Platform name duplicates a common entry: {owner} {key}')
            lock.names[owner][key] = (name, shape)
    if target != LINUX:
        lock.path = profile / target / 'names.lock.json'
    return lock
