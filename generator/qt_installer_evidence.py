"""Verify the shipped macOS files against Qt's published installer archives.

Qt signs its frameworks after it writes the binary SPDX checksums. The
installer contains the signed file and its original SPDX document together.
Index the official archive once during release preparation, then check both
members when attributing a signed file to that document.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree

from qt_targets import installed_version


def fetch(url):
    return subprocess.check_output(['curl', '--proto', '=https', '--proto-redir', '=https',
                                    '--retry', '3', '--max-time', '60', '-fsSL', url])


def archive_locations(version):
    tag = version.replace('.', '')
    base = 'https://download.qt.io/online/qtsdkrepository/mac_x64/'
    repositories = [f'desktop/qt6_{tag}/qt6_{tag}',
                    f'extensions/qtwebengine/{tag}/clang_64', f'extensions/qtpdf/{tag}/clang_64']
    locations = {}
    for repository in repositories:
        url = base + repository + '/'
        metadata = ElementTree.fromstring(fetch(url + 'Updates.xml'))
        for package in metadata.findall('PackageUpdate'):
            name = package.findtext('Name')
            if not name or not name.endswith('.clang_64'):
                continue
            prefix = package.findtext('Version')
            for archive in (package.findtext('DownloadableArchives') or '').split(','):
                archive = archive.strip()
                if not archive.endswith('.7z') or '-debug-' in archive:
                    continue
                full_name = prefix + archive
                location = url + name + '/' + full_name
                for filename in (archive, full_name):
                    if filename in locations and locations[filename] != location:
                        raise ValueError('Ambiguous Qt installer archive: ' + filename)
                    locations[filename] = location
    return locations


def prepare(qt, directory):
    import py7zr
    from py7zr.io import HashIOFactory
    directory = Path(directory)
    version = installed_version(qt)
    locations = archive_locations(version)
    archives = {}
    for path in sorted(directory.glob('*.7z')):
        url = locations.get(path.name)
        if not url:
            raise ValueError('Archive absent from the Qt macOS release metadata: ' + path.name)
        expected = fetch(url + '.sha256').decode().split()[0].lower()
        with path.open('rb') as stream:
            checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
        if checksum != expected:
            raise ValueError('Qt installer archive checksum mismatch: ' + path.name)
        print('Indexing verified Qt installer archive: ' + path.name, flush=True)
        hashes = HashIOFactory()
        with py7zr.SevenZipFile(path) as archive:
            members = [f.filename for f in archive.list() if not f.is_directory and
                       f.filename.startswith(('lib/', 'libexec/', 'sbom/', 'plugins/', 'qml/', 'bin/'))]
            archive.extract(targets=members, factory=hashes)
        archives[url] = dict(sha256=checksum, files={name: writer.read().hex()
                             for name, writer in sorted(hashes.products.items())})
    if not archives:
        raise ValueError('Missing retained Qt installer archives in ' + str(directory))
    with tempfile.NamedTemporaryFile(mode='w', dir=directory, delete=False) as output:
        json.dump(dict(version=version, archives=archives), output, sort_keys=True)
    Path(output.name).replace(directory / 'installer-members.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qt-root', type=Path, required=True)
    parser.add_argument('--archives', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.qt_root, args.archives)
