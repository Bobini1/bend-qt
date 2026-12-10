"""Branch-only smoke probe exercising the real bundled runtime and loader."""
import os
from pathlib import Path
import platform
import shutil
import subprocess as sp
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'generator'))
from runtime_layout import is_native_magic, module_binary
from runtime_selection import elf_dependencies, macho_links, kit_dependency
from runtime_bundle import embed
from runtime_deployment import loader
from package_target import host,is_macos

kit,work=map(lambda x:Path(x).resolve(),sys.argv[1:])
work.mkdir(parents=True,exist_ok=True)
target=host()
mac=is_macos(target)
files, deps, aliases, modules, order={},{},{},{},[]
def add(path):
    actual=path.resolve()
    name=actual.relative_to(kit).as_posix()
    if name in deps: return name
    files[name]=actual
    deps[name]=[]
    if mac:
        names,rpaths=macho_links(actual,platform.machine())
        linked=[kit_dependency(kit,actual,n,rpaths) for n in names]
    else:
        linked=[kit/'lib'/n for n in elf_dependencies(actual)]
    for lib in linked:
        if lib and lib.is_file():
            deps[name].append(add(lib))
    if name.startswith('lib/'):
        order.append(name)
    return name

for module in ['QtCore','QtGui','QtWidgets','QtQml']:
    modules[module]=add(module_binary(kit,module))

extension='dylib' if mac else 'so'
add(kit/'plugins/platforms'/('libqoffscreen.'+extension))
for path in (kit/'qml/QtQml').rglob('*'):
    if not path.is_file() or path.is_symlink(): continue
    with path.open('rb') as f: binary=is_native_magic(f.read(4))
    if binary: add(path)
    else: files[path.relative_to(kit).as_posix()]=path

if mac:
    # Preserve the installer bytes checked by each signed framework.
    versions={x.parent for x in files.values() if x.parent.parent.name=='Versions'}
    for version in versions:
        for path in version.rglob('*'):
            if path.is_file() and not path.is_symlink():
                files[path.relative_to(kit).as_posix()]=path
else:
    for p in (kit/'lib').glob('*.so*'):
        if p.is_symlink() and (name:=p.resolve().relative_to(kit).as_posix()) in files:
            aliases[p.relative_to(kit).as_posix()]=name

selection=dict(target=target,files=files,dependencies=deps,aliases=aliases,module_paths=modules,preload_order=order)
print(f'Packing {len(files)} Qt files for {target}, {sum(p.stat().st_size for p in files.values())} bytes',flush=True)
(work/'probe.cpp').write_text('''#include <QtWidgets/QApplication>
#include <QtWidgets/QPushButton>
#include <QtQml/QQmlEngine>
#include <QtQml/QQmlComponent>
#include <cstdio>
extern "C" int probe(int argc,char **argv,const char* root){
    QApplication app(argc,argv);
    QPushButton button("button");
    QQmlEngine engine;
    QQmlComponent component(&engine);
    component.setData("import QtQml\\nQtObject { property int answer: 42 }",QUrl());
    auto *object=component.create();
    if(!object){fprintf(stderr,"%s\\n", qPrintable(component.errorString()));return 4;}
    bool ok=object->property("answer").toInt()==42 && button.text()=="button" && qVersion()==QByteArray("6.12.0");
    delete object;
    printf("QT_SMOKE qt=%s widgets=%d qml=%d cache=%s\\n",qVersion(),button.text()=="button",ok,root);
    return !ok;
}
''')
flags=['-F'+str(kit/'lib'),'-dynamiclib'] if mac else ['-shared']
sp.run(['c++','-std=c++17','-fPIC','-I'+str(kit/'include'),*flags,work/'probe.cpp','-o',work/('libprobe.'+extension),*[kit/m for m in modules.values()]],check=True)
import importlib.util
import json
probe='lib/libprobe.'+extension
files[probe]=work/('libprobe.'+extension)
framework_root=None
if mac:
    import hashlib
    from runtime_layout import is_framework_header
    from runtime_release import deploy_macos_runtime
    def digest(p):
        with p.open('rb') as binary: return hashlib.file_digest(binary,'sha256').hexdigest()
    headers={n:{'sha256':digest(p)} for n,p in files.items() if is_framework_header(n)}
    assert headers
    files={n:p for n,p in files.items() if n not in headers}
    expected={n:digest(p) for n,p in files.items()}
    manifest=work/'fixture-manifest.json'
    data={'excluded_assets':headers}
    installer_files=files.copy(); installer_hashes=expected.copy()
    framework_root=deploy_macos_runtime(kit,manifest,data,files,expected,work/'deployment',set(deps),target)
    # Repeat verification using only the signed and hashed manifest reference.
    assert deploy_macos_runtime(kit,manifest,json.loads(manifest.read_text()),installer_files,installer_hashes,None,set(deps),target)==framework_root
    print(f'Staged Qt frameworks, removed {len(headers)} SDK headers, verified deployed signatures',flush=True)
bundle=embed(files,aliases=aliases,framework_root=framework_root,target=target)
src=bundle['c']+loader(selection,list(modules))+'''
static Term run_smoke(Env e, Term *fields, IoWork *work){
    void *modules[4];
    if (getenv("BQT_TEST_EXTRACT")) {
        const char *extraction=bqt_bundle_materialize();
        return extraction ? io_fail(e,EIO,extraction) : io_done(e, io_str(e, bqt_bundle_root, strlen(bqt_bundle_root)));
    }
    const char* error=bqt_runtime_prepare();
    if (!error) error=bqt_runtime_load_modules(modules);
    char path[PATH_MAX];
    if (!error) error=bqt_runtime_path(path,sizeof path,"@PROBE@");
    if (!error) {
        void *plugin=dlopen(path,RTLD_NOW|RTLD_LOCAL);
        if (!plugin) error=dlerror();
        else {
            int (*test)(int,char **,const char *)=(int(*)(int,char **,const char *))dlsym(plugin,"probe");
            if (!test || test(io_argc, io_argv, bqt_bundle_root)) error="Widget or QML check failed";
        }
    }
    return error ? io_fail(e,EIO,error) : io_done(e, io_str(e, bqt_bundle_root, strlen(bqt_bundle_root)));
}
static void __attribute__((constructor)) register_smoke(void){
    io_eff(CID(smoke),run_smoke);
}
'''.replace('@PROBE@',probe)
package=work/'package'; package.mkdir(exist_ok=True)
(package/'qt.c').write_text(src)
(package/'qt.bend').write_text('import Base\n'+bundle['bend']+'''
def smoke() -> IO(Result<&1, &1, U32 & String, String>):
  import "./qt.c"
''')
(package/'coverage.json').write_text(json.dumps({'bundled_runtime':True}))
for n,c in bundle['assets'].items(): (package/n).write_text(c)
consumer='''import Base
import ../../packages/qt612/qt.bend as Qt
def main() -> IO(Unit):
  do IO<Unit>:
    root: String <- IO.try(String, Qt.smoke())
    IO.print("Bend consumer loaded Qt from " ++ root)
'''
spec=importlib.util.spec_from_file_location('qt_check',ROOT/'scripts/check-qt612.py')
checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)
cache=work/'build-cache';cache.mkdir(exist_ok=True)
env=dict(os.environ,BEND_NO_TELEMETRY='1',QT_QPA_PLATFORM='offscreen',XDG_CACHE_HOME=str(cache),BEND_QT_CACHE_DIR=str(cache))
diagnostics=work/'hub'; marker='QT_SMOKE qt=6.12.0 widgets=1 qml=1'
try:
    receipt=checker.check_package(package,[('smoke',consumer,marker)],env,[None],diagnostics,jobs=1)
except Exception:
    for log in sorted(diagnostics.glob('*.log')):
        print(log.name, log.read_text()[-6000:], flush=True)
    raise
fetches={p.rsplit('/',1)[-1] for p in receipt['fetches']}
assert {'qt.bend','qt.c','manifest',*bundle['assets']}<=fetches
print(f'Fresh stock Bend native build fetched {len(fetches)} files; architecture {receipt["builds"][0]["architecture"]}', flush=True)
shutil.copy2(diagnostics/'smoke',work/'smoke')
