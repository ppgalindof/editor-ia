"""Windows desktop launcher for the local Python production worker."""
from datetime import datetime
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from urllib.parse import urlsplit
from ambiente import production_environment, powershell, executable


ROOT=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
JOBS=ROOT/'.local/pipeline/jobs'
STAGES=('source','transcript','selection','direction','metadata','plan','render','thumbnail','shorts','qa','review','publish')
LABELS=dict(source='Fonte e créditos',transcript='Transcrição',selection='Seleção editorial',direction='Direção artística',metadata='Metadados',plan='Plano',render='Renderização',thumbnail='Thumbnail',shorts='Shorts',qa='Validação técnica',review='Revisão editorial',publish='Entrega e publicação')
STATES=dict(queued='Na fila',running='Executando',blocked='Pendência',ready_local='Concluído localmente',scheduled='Agendado',canceled='Cancelado',retryable_error='Falha temporária',failed='Falha')
CREDIT_LABELS={'title':'Título original','preacher':'Pregador','church':'Igreja','preached':'Data da pregação','source':'Link da fonte original'}


def slug(value):
    return re.sub(r'[^A-Za-z0-9_-]+','-',value).strip('-')[:80] or 'Pregacao'


def command(*args):
    python,env=production_environment(ROOT)
    script=ROOT/'scr/pipeline.py'
    if not script.is_file(): raise FileNotFoundError(f'Script não encontrado: {script}. Mantenha o aplicativo na raiz do Editor IA.')
    return subprocess.run([python,'-B',str(script),*map(str,args)],cwd=ROOT,env=env,
                          capture_output=True,text=True,encoding='utf8',errors='replace',
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)


class CreditsDialog(simpledialog.Dialog):
    def __init__(self,parent,credits):
        self.credits=credits
        super().__init__(parent,'Créditos para publicação')

    def body(self,frame):
        ttk.Label(frame,text='A edição está pronta. Informe os créditos para continuar a publicação.').grid(row=0,column=0,columnspan=2,pady=(0,12))
        self.entries={}
        for row,(key,label) in enumerate(CREDIT_LABELS.items(),1):
            ttk.Label(frame,text=label).grid(row=row,column=0,sticky='w',pady=4)
            value=tk.StringVar(value=self.credits.get(key) or '')
            entry=ttk.Entry(frame,textvariable=value,width=55); entry.grid(row=row,column=1,sticky='ew',padx=(8,0),pady=4)
            self.entries[key]=value
            if row==1: first=entry
        return first

    def validate(self):
        values={key:value.get().strip() for key,value in self.entries.items()}
        if any(not value or '<' in value or '>' in value for value in values.values()) or not re.fullmatch(r'https?://[^\s]+',values['source']):
            messagebox.showwarning('Créditos','Preencha os cinco campos e informe o link público da pregação.',parent=self)
            return False
        return True

    def apply(self):
        self.result=dict(self.credits,**{key:value.get().strip() for key,value in self.entries.items()})


class Launcher:
    def __init__(self,root):
        self.root=root; self.events=queue.Queue(); self.running=False; self.asked=set()
        root.title('Tomoteros — Editor IA'); root.geometry('800x650'); root.minsize(700,570)
        frame=ttk.Frame(root,padding=18); frame.pack(fill='both',expand=True); frame.columnconfigure(1,weight=1)
        ttk.Label(frame,text='Produção Tomoteros',font=('Segoe UI',21,'bold')).grid(row=0,column=0,columnspan=3,sticky='w')
        ttk.Label(frame,text='Selecione um vídeo local ou cole o link da pregação no SermonAudio.').grid(row=1,column=0,columnspan=3,sticky='w',pady=(0,18))
        self.source=tk.StringVar(); self.name=tk.StringVar(); self.credits=tk.StringVar(); self.rights=tk.StringVar(); self.publish=tk.BooleanVar(value=True); self.job=tk.StringVar()
        ttk.Label(frame,text='Vídeo ou link').grid(row=2,column=0,sticky='w',pady=5)
        entry=ttk.Entry(frame,textvariable=self.source); entry.grid(row=2,column=1,sticky='ew',padx=(12,0),pady=5); entry.focus_set()
        ttk.Button(frame,text='Selecionar vídeo…',command=lambda:self.browse(self.source,[('Vídeo','*.mp4 *.mov *.mkv *.webm *.avi'),('Todos','*.*')])).grid(row=2,column=2,padx=(8,0))
        self.advanced=tk.BooleanVar(value=False)
        ttk.Checkbutton(frame,text='Opções avançadas / vídeo local',variable=self.advanced,command=self.toggle_details).grid(row=3,column=0,columnspan=3,sticky='w',pady=5)
        self.details=ttk.Frame(frame); self.details.grid(row=4,column=0,columnspan=3,sticky='ew'); self.details.columnconfigure(1,weight=1)
        for row,label,var in [(0,'Nome da edição (opcional)',self.name),(1,'Créditos JSON (opcional)',self.credits),(2,'Evidência dos direitos',self.rights)]:
            ttk.Label(self.details,text=label).grid(row=row,column=0,sticky='w',pady=5)
            ttk.Entry(self.details,textvariable=var).grid(row=row,column=1,columnspan=2 if row!=1 else 1,sticky='ew',padx=(12,0),pady=5)
        ttk.Button(self.details,text='Procurar…',command=lambda:self.browse(self.credits,[('JSON','*.json'),('Todos','*.*')])).grid(row=1,column=2,padx=(8,0))
        self.details.grid_remove()
        ttk.Checkbutton(frame,text='Agendar no YouTube após revisão e confirmação dos direitos',variable=self.publish).grid(row=6,column=0,columnspan=3,sticky='w',pady=8)
        controls=ttk.Frame(frame); controls.grid(row=7,column=0,columnspan=3,sticky='ew',pady=(6,12))
        self.start_btn=ttk.Button(controls,text='Iniciar produção',command=self.start); self.start_btn.pack(side='left',padx=(0,8))
        self.resume_btn=ttk.Button(controls,text='Retomar job',command=self.resume); self.resume_btn.pack(side='left',padx=(0,8))
        ttk.Button(controls,text='Cancelar',command=self.cancel).pack(side='left',padx=(0,8))
        ttk.Button(controls,text='Abrir exports',command=lambda:os.startfile(ROOT/'exports')).pack(side='right')
        ttk.Button(controls,text='Abrir mídia',command=self.open_media).pack(side='right',padx=(0,8))
        ttk.Label(frame,text='Job').grid(row=8,column=0,sticky='w')
        self.jobs=ttk.Combobox(frame,textvariable=self.job,state='readonly'); self.jobs.grid(row=8,column=1,sticky='ew',padx=(12,0))
        ttk.Button(frame,text='Abrir pendências',command=self.open_job).grid(row=8,column=2,padx=(8,0))
        self.status=tk.StringVar(value='Pronto para iniciar.')
        ttk.Label(frame,textvariable=self.status,wraplength=740).grid(row=9,column=0,columnspan=3,sticky='w',pady=(12,5))
        self.progress=ttk.Progressbar(frame,maximum=len(STAGES)); self.progress.grid(row=10,column=0,columnspan=3,sticky='ew')
        self.log=tk.Text(frame,height=12,wrap='word',state='disabled',font=('Consolas',10)); self.log.grid(row=11,column=0,columnspan=3,sticky='nsew',pady=(12,0)); frame.rowconfigure(11,weight=1)
        self.refresh_jobs(); root.after(700,self.tick)

    def toggle_details(self):
        if self.advanced.get(): self.details.grid()
        else: self.details.grid_remove()

    def browse(self,var,types):
        path=filedialog.askopenfilename(filetypes=types)
        if path: var.set(path)

    def refresh_jobs(self):
        values=[p.parent.name for p in sorted(JOBS.glob('*/state.json'),key=lambda p:p.stat().st_mtime,reverse=True)]
        self.jobs['values']=values
        if not self.job.get() and values: self.job.set(values[0])

    def append(self,text):
        self.log.configure(state='normal'); self.log.insert('end',text+'\n'); self.log.see('end'); self.log.configure(state='disabled')

    def launch(self,identifier,actions):
        if self.running: return
        self.running=True; self.job.set(identifier); self.start_btn.configure(state='disabled'); self.resume_btn.configure(state='disabled')
        def task():
            try:
                for args in actions:
                    result=command(*args)
                    if result.returncode:
                        message=result.stderr.strip() or result.stdout.strip() or 'Falha ao executar o comando.'
                    else:
                        try:
                            data=json.loads(result.stdout)
                            if isinstance(data,dict):
                                phase=data.get('next'); message=STATES.get(data.get('status'), 'Comando concluído.')
                                if phase: message+=f' — {LABELS.get(phase,phase)}'
                                error=data.get('stages',{}).get(phase,{}).get('error')
                                if error: message+=f'\n{error}'
                            else: message='Comando concluído.'
                        except (ValueError,TypeError): message=result.stdout.strip() or 'Comando concluído.'
                    self.events.put(('log',message))
                    if result.returncode: break
                self.events.put(('done',identifier))
            except Exception as exc:
                self.events.put(('log',str(exc))); self.events.put(('done',identifier))
        threading.Thread(target=task,daemon=True).start()

    def start(self):
        raw=self.source.get().strip().strip('"')
        if not raw: return messagebox.showwarning('Fonte','Selecione um vídeo local ou cole o link da pregação.')
        url=urlsplit(raw)
        if url.scheme=='https' and url.hostname:
            if url.hostname not in ('sermonaudio.com','www.sermonaudio.com'):
                return messagebox.showwarning('Fonte','O adaptador de links atual aceita SermonAudio. Para outras fontes, selecione a gravação local.')
            source_flag='--url'; base=slug(url.path.rstrip('/').split('/')[-1]); source=raw
        else:
            path=Path(raw)
            if not path.is_file(): return messagebox.showwarning('Fonte','Arquivo não encontrado.')
            source_flag='--file'; base=slug(path.stem); source=str(path.resolve())
        date=datetime.now().strftime('%Y%m%d-%H%M%S')
        identifier=f'job-{base}-{date}'; name=slug(self.name.get()) if self.name.get().strip() else f'{base}-{date}'
        args=['enqueue','--job',identifier,'--name',name,source_flag,source,'--publish' if self.publish.get() else '--no-publish']
        cfg=ROOT/'.local/pipeline-config.json'
        if cfg.exists(): args.extend(['--config',cfg])
        if self.credits.get().strip(): args.extend(['--credits',self.credits.get().strip().strip('"')])
        if self.rights.get().strip(): args.extend(['--rights-evidence',self.rights.get().strip()])
        self.launch(identifier,[args,['run','--job',identifier]])

    def resume(self):
        if self.job.get(): self.launch(self.job.get(),[['resume','--job',self.job.get()]])

    def cancel(self):
        identifier=self.job.get()
        if identifier and (JOBS/identifier/'state.json').exists():
            threading.Thread(target=lambda:self.events.put(('log',command('cancel','--job',identifier).stdout)),daemon=True).start()

    def open_job(self):
        identifier=self.job.get()
        if identifier and (JOBS/identifier).exists(): os.startfile(JOBS/identifier)

    def open_media(self):
        identifier=self.job.get()
        if identifier and (ROOT/'midia'/identifier).exists(): os.startfile(ROOT/'midia'/identifier)

    def collect_credits(self,identifier):
        state=json.loads((JOBS/identifier/'state.json').read_text(encoding='utf8'))
        error=state.get('stages',{}).get('publish',{}).get('error','')
        if state.get('status')!='blocked' or not error.startswith('Créditos pendentes para publicar.'):
            return False
        path=ROOT/'midia'/identifier/'creditos.json'
        credits=json.loads(path.read_text(encoding='utf-8-sig'))
        dialog=CreditsDialog(self.root,credits)
        if dialog.result is None: return False
        temp=path.with_suffix('.working.json')
        temp.write_text(json.dumps(dialog.result,ensure_ascii=False,indent=2),encoding='utf8'); temp.replace(path)
        self.launch(identifier,[['resume','--job',identifier]])
        return True

    def tick(self):
        identifier=self.job.get(); path=JOBS/identifier/'state.json'
        if identifier and path.exists():
            try:
                state=json.loads(path.read_text(encoding='utf8')); stages=state.get('stages',{})
                done=sum(r.get('status')=='done' for r in stages.values()); self.progress['value']=done
                next_stage=next((s for s in STAGES if stages.get(s,{}).get('status')!='done'),None)
                record=stages.get(next_stage,{}) if next_stage else {}
                status=state['status']; text=f'{STATES.get(status,status)} — {LABELS.get(next_stage,"Concluído")} ({done}/{len(STAGES)})'
                if record.get('error'): text+='\n'+record['error']
                self.status.set(text)
            except (OSError,ValueError,KeyError): pass
        while True:
            try: kind,value=self.events.get_nowait()
            except queue.Empty: break
            if kind=='log': self.append(value)
            else:
                self.running=False; self.start_btn.configure(state='normal'); self.resume_btn.configure(state='normal'); self.refresh_jobs()
                if (JOBS/value/'state.json').is_file() and self.collect_credits(value): continue
                result=ROOT/'midia'/value/'publication-result.local.json'
                if result.exists() and value not in self.asked:
                    data=json.loads(result.read_text(encoding='utf8'))
                    if data.get('status')=='scheduled' and data.get('offer_short'):
                        self.asked.add(value)
                        if messagebox.askyesno('Vídeo programado','Quer criar um Short de até um minuto desta edição?'):
                            self.launch(value,[['derive-short','--job',value]])
        self.root.after(700,self.tick)


def main():
    if len(sys.argv)==3 and sys.argv[1]=='--self-test':
        python,env=production_environment(ROOT)
        help_result=command('--help')
        report={'root':str(ROOT),'pipeline':help_result.returncode==0,'tk':tk.Tcl().eval('info patchlevel'),
                'python':python,'powershell':powershell(),
                'tools':{name:executable(name,env['PATH']) for name in ('ffmpeg','ffprobe','curl','codex')}}
        Path(sys.argv[2]).write_text(json.dumps(report),encoding='utf8')
        if help_result.returncode: sys.exit(help_result.returncode)
        return
    root=tk.Tk(); Launcher(root); root.mainloop()


if __name__=='__main__': main()
