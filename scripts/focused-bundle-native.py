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
bundle=embed(files,aliases=aliases,framework_root=kit if mac else None,target=target)
preamble='''#define _GNU_SOURCE
#define BQT_BUNDLE_STANDALONE 1
typedef unsigned long Term, Env, IoWork;
#define term_pak(...) 0
#define io_eff(...) ((void)0)
#define CID(...) 1
#define FID(...) 1
'''
src=preamble+bundle['c'].replace('#ifdef CID(native_Runtime_bundleHost)','#if 1')+loader(selection,list(modules))
for text in bundle['assets'].values():
    src+='\n'+text
src+='''
int main(int argc, char **argv){
    void *modules[4];
    const char* error=bqt_runtime_prepare();
    if (!error) error=bqt_runtime_load_modules(modules);
    if(error){fprintf(stderr,"Qt setup: %s\\n", error);return 1;}
    void *plugin=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);
    if(!plugin){fprintf(stderr,"Probe: %s\\n",dlerror());return 2;}
    int (*test)(int,char **,const char *)=(int(*)(int,char **,const char *))dlsym(plugin,"probe");
    return test ? test(1,argv,bqt_bundle_root) : 3;
}
'''
(work/'entry.c').write_text(src)
sp.run(['cc','-O0',work/'entry.c','-o',work/'smoke',*([] if mac else ['-ldl'])],check=True)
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
