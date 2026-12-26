"""Frosty154 1.5.5. Local, reversible setup for MSFS 2024 on Windows."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
from datetime import datetime
import os, json, stat, queue, threading, tempfile
import packages as pkg
import shutil

TITLES = {pkg.APP:'Frosty154 EFB', pkg.NEW:'Frosty154 Tu-154M snow and glass'}

def plain(path):
    if path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError('Linked files or folders are unsupported: '+str(path))

def validate(folder, name):
    plain(folder)
    for item in folder.rglob('*'):
        plain(item)
    meta = json.loads((folder/'manifest.json').read_bytes())
    if (meta.get('creator')!='IKI_SIMOPS' or meta.get('title')!=TITLES[name]
        or meta.get('package_version') not in ('1.5.1','1.5.2','1.5.3','1.5.4','1.5.5')):
        raise ValueError('Unrecognized package. Nothing moved: '+str(folder))
    files={p.relative_to(folder).as_posix():p.stat().st_size for p in folder.rglob('*') if p.is_file() and p!=folder/'layout.json'}
    listed={item['path']:item['size'] for item in json.loads((folder/'layout.json').read_bytes())['content']}
    if files!=listed or 'manifest.json' not in files:
        raise ValueError('Package contents differ from layout. Inspect '+str(folder))

def run(source, install, progress=print, destination=None):
    if os.name!='nt':raise OSError('Windows required')
    root=Path(destination or source).resolve(strict=True)
    if not root.is_dir() or root==root.parent or (root/'manifest.json').exists() or root.name.lower() in TITLES:
        raise ValueError("Select a parent folder for the two packages, not a drive or aircraft.")
    for folder in (root,*root.parents):
        if (folder/pkg.MODEL).is_dir():
            raise ValueError("Choose a destination outside the aircraft package.")
    plain(root)
    for name in TITLES:
        if os.path.lexists(root/name):
            try:plain(root/name)
            except ValueError:raise ValueError("Linked Frosty154 entry detected. Disable the two Frosty154 links in Addons Linker, then select their actual library folder.")
    existing=[n for n in TITLES if os.path.lexists(root/n)]
    if existing and len(existing)!=2:raise ValueError('Incomplete pair. Inspect both Frosty154 folders first.')
    if not install and not existing:raise ValueError('No Frosty154 packages installed here.')
    for n in existing:validate(root/n,n)
    if install:
        base=pkg.locate(Path(source))
        if root.is_relative_to(base.resolve()):
            raise ValueError("Use a destination outside the aircraft.")
        if shutil.disk_usage(root).free < 1024**3:
            raise ValueError("Allow at least 1 GB free on the destination drive.")
    work=Path(tempfile.mkdtemp(prefix='Frosty154-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-',dir=root.parent))
    old=work/'Previous'; new=work/'Build'
    if install:
        progress('Building the aircraft visuals and EFB locally. Please wait...')
        pkg.build(base,new)
        for n in TITLES:validate(new/n,n)
        for p in (new/pkg.NEW/pkg.MODEL).glob('*.xml'):
            pkg.check('FSDT_GSX_DEICING_STATE' in p.read_text(encoding='utf-8'),'GSX check failed')
    progress('Checking package folders...')
    moved=[];added=[]
    try:
        if existing:
            old.mkdir()
            for n in existing:
                validate(root/n,n)
                (root/n).rename(old/n)
                moved.append(n)
        if install:
            for n in TITLES:
                (new/n).rename(root/n)
                added.append(n)
    except Exception as exc:
        for n in reversed(added):
            (root/n).rename(new/n)
        for n in reversed(moved):
            (old/n).rename(root/n)
        raise RuntimeError('Operation interrupted. Check '+str(work)) from exc
    if install:new.rmdir()
    if not existing:work.rmdir()
    return ('Installed 1.5.5.' if install else 'Uninstalled.')+('\nPrevious files saved outside Community:\n'+str(old) if existing else '')


import re
def detect():
    paths=[Path(os.environ['APPDATA'])/'Microsoft Flight Simulator 2024',Path(os.environ['LOCALAPPDATA'])/'Packages/Microsoft.Limitless_8wekyb3d8bbwe/LocalCache']
    roots=[]
    for path in paths:
        cfg=path/'UserCfg.opt'
        if cfg.is_file():
            hit=re.search(r'InstalledPackagesPath\s+"([^"]+)"',cfg.read_text(encoding='utf-8-sig',errors='ignore'),re.I)
            if hit:
                base=Path(os.path.expandvars(hit[1]))
                if base.is_absolute():roots.append(base if base.name.lower()=='community' else base/'Community')
    roots.extend(p/'Packages/Community' for p in paths)
    options=[]
    for root in dict.fromkeys(roots):
        try:
            if not root.is_dir():continue
            if (root/pkg.NEW).exists() or (root/pkg.APP).exists():return root
            pkg.locate(root)
            options.append(root)
        except (ValueError,OSError):continue
    if options:return options[0]
    raise ValueError('Tu-154M 0.10.0 not detected. Select your Community folder.')



def ui():
    import tkinter as tk
    from tkinter import filedialog,messagebox
    w=tk.Tk()
    w.title('Frosty154  |  1.5.5')
    icon=Path(__file__).with_suffix('.ico')
    if icon.exists():w.iconbitmap(str(icon))
    bg='#091827'; mint='#78ead7'; dim='#b3cede'
    w.configure(bg=bg);w.geometry('780x570');w.minsize(740,560)
    def label(t,size=10,color=dim):
        obj=tk.Label(w,text=t,font=('Segoe UI',size),fg=color,bg=bg,anchor='w',justify='left',wraplength=705)
        obj.pack(fill='x',padx=30,pady=4)
        return obj
    label('FROSTY154     /     TU-154M                                    1.5.5',19,mint)
    label('MSFS 2024    /    Close the simulator before installing or removing effects.')
    config=Path(os.environ['LOCALAPPDATA'])/'IKI_SIMOPS'/'Frosty154'/'folders.json'
    try:
        saved=json.loads(config.read_bytes())
        if not isinstance(saved,dict):saved={}
    except (OSError,ValueError):saved={}
    try:auto=str(detect())
    except (OSError,ValueError,KeyError):auto=''
    source=tk.StringVar(value=saved.get('source',auto))
    dest=tk.StringVar(value=saved.get('destination',auto))
    busy=False;buttons=[];events=queue.Queue()
    def browse(var):
        path=filedialog.askdirectory(mustexist=True,initialdir=var.get() if Path(var.get()).is_dir() else None)
        if path:var.set(path)
    def field(title,var):
        label(title,11,'white')
        f=tk.Frame(w,bg=bg);f.pack(fill='x',padx=30,pady=4)
        e=tk.Entry(f,textvariable=var,font=('Segoe UI',11),bg='#183249',fg='white',insertbackground='white',relief='flat')
        e.pack(side='left',expand=True,fill='x',ipady=7)
        b=tk.Button(f,text='Browse...',command=lambda:browse(var),relief='flat',bg='#dce9f4',width=12)
        b.pack(side='right',padx=5,ipady=3);buttons.extend([e,b])
    field('01    Aircraft source   /   Native Tu-154M folder, library or Community',source)
    info=label('',10,mint)
    def update(*args):
        try:
            if not source.get().strip():raise ValueError('Select the native aircraft folder.')
            base=pkg.locate(Path(source.get().strip().strip('"')))
            info.config(text='Found '+base.name+'  /  manifest 0.10.0  /  RC label not verified',fg=mint)
        except Exception as exc:info.config(text=str(exc)[:145],fg='#f5bd78')
    source.trace_add('write',update);update()
    field('02    Destination   /   Community or a physical Addons Linker library folder',dest)
    label('Linker users: disable old Frosty154 links first. After installation enable both generated packages and the base aircraft in Linker. The original model stays unchanged.')
    status=label('Ready. Install checks model compatibility before replacing any Frosty154 files.',10,'white')
    footer=tk.Frame(w,bg=bg);footer.pack(side='bottom',fill='x',padx=30,pady=13)
    tk.Label(footer,text='Irakli Bazadze  /  IKI_SIMOPS    •    Built with assistance from ChatGPT',bg=bg,fg=dim,font=('Segoe UI',9)).pack(anchor='w',pady=7)
    def poll():
        nonlocal busy
        while not events.empty():
            tag,msg=events.get()
            status.config(text=msg[:220])
            if tag!='info':
                busy=False
                for b in buttons:b.config(state='normal')
                (messagebox.showinfo if tag=='done' else messagebox.showerror)('Frosty154',msg)
                return
        w.after(150,poll)
    def go(install):
        nonlocal busy
        if busy:return
        src=source.get().strip().strip('"');dst=dest.get().strip().strip('"')
        try:
            if not dst or not Path(dst).is_absolute():raise ValueError('Select a full destination path.')
            target=Path(dst).resolve(strict=True)
            if install:
                if not src or not Path(src).is_absolute():raise ValueError('Select a full aircraft source path.')
                base=pkg.locate(Path(src))
        except Exception as exc:messagebox.showerror('Frosty154',str(exc));return
        action='Install' if install else 'Uninstall'
        msg=('Read aircraft from:\n'+str(base.resolve())+'\n\n' if install else '')+action+' iki-frosty154-efb and zz-iki-frosty154 in:\n'+str(target)+'\n\nClose MSFS first. Existing recognized packages will be moved to a recovery folder beside the destination.'
        if not messagebox.askokcancel(action,msg):return
        def worker():
            try:
                result=run(src,install,lambda t:events.put(('info',t)),target)
                try:
                    config.parent.mkdir(parents=True,exist_ok=True)
                    config.write_text(json.dumps(dict(source=src,destination=str(target))),encoding='utf8')
                except OSError:result+='\nFolder preferences were not saved.'
                events.put(('done',result))
            except Exception as exc:events.put(('error',str(exc)))
        busy=True
        for b in buttons:b.config(state='disabled')
        threading.Thread(target=worker,daemon=True).start();w.after(150,poll)
    for text,flag in [('Install',True),('Uninstall',False)]:
        b=tk.Button(footer,text=text,command=lambda i=flag:go(i),width=18,pady=7,font=('Segoe UI',11,'bold'),relief='flat',bg=mint if flag else '#dce9f4',fg=bg)
        b.pack(side='left',padx=4);buttons.append(b)
    w.protocol('WM_DELETE_WINDOW',lambda:None if busy else w.destroy())
    w.mainloop()

if __name__=='__main__':ui()
