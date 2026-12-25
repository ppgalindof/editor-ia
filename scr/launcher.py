"""Windows desktop launcher for the local Python production worker."""
import argparse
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
from monitor import STAGES, LABELS, STATES, snapshot, brief_error, production_progress
from jsonio import save_json


ROOT=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
JOBS=ROOT/'.local/pipeline/jobs'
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


def production_request(source_flag, source, base, name='', publish=False):
    date=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    identifier=f'job-{base}-{date}'
    args=['enqueue','--job',identifier,'--name',slug(name) if name else f'{base}-{date}',
          source_flag,source,'--formats','long,shorts','--publish' if publish else '--no-publish']
    cfg=ROOT/'.local/pipeline-config.json'
    if cfg.is_file(): args.extend(['--config',cfg])
    return identifier,args


def start_file(argv):
    parser=argparse.ArgumentParser(prog='EditorIA.exe --start-file')
    parser.add_argument('file',type=Path)
    parser.add_argument('--name',default='')
    parser.add_argument('--publish',action='store_true')
    parser.add_argument('--credits',type=Path)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args(argv)
    report=args.report.resolve()
    identifier=None
    try:
        source=args.file.resolve(strict=True)
        if not source.is_file():
            raise ValueError('Selecione um arquivo de vídeo.')
        name=args.name.strip()
        identifier,request=production_request('--file',source,slug(name or source.stem),name,args.publish)
        request.extend(['--editorial-mode','codex'])
        if args.credits: request.extend(['--credits',args.credits.resolve(strict=True)])
        for action in (request,['start','--job',identifier]):
            result=command(*action)
            if result.returncode:
                raise RuntimeError(result.stderr.strip() or result.stdout.strip() or 'Falha no worker local.')
        outcome=json.loads(result.stdout)
    except (OSError,ValueError,RuntimeError) as exc:
        save_json(report,{'id':identifier,'status':'error','error':str(exc)})
        return 1
    save_json(report,outcome)
    return 0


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
        self.messages={}; self.displayed_log=None; self.short_job=None; self.short_started=None
        root.title('Tomoteros — Editor IA 0.6.4'); root.geometry('900x740'); root.minsize(790,640)
        frame=ttk.Frame(root,padding=18); frame.pack(fill='both',expand=True); frame.columnconfigure(1,weight=1)
        ttk.Label(frame,text='Produção Tomoteros',font=('Segoe UI',21,'bold')).grid(row=0,column=0,columnspan=3,sticky='w')
        ttk.Label(frame,text='Selecione um vídeo local ou cole o link da pregação no SermonAudio.').grid(row=1,column=0,columnspan=3,sticky='w',pady=(0,18))
        self.source=tk.StringVar(); self.name=tk.StringVar(); self.credits=tk.StringVar(); self.publish=tk.BooleanVar(value=True); self.job=tk.StringVar()
        ttk.Label(frame,text='Vídeo ou link').grid(row=2,column=0,sticky='w',pady=5)
        entry=ttk.Entry(frame,textvariable=self.source); entry.grid(row=2,column=1,sticky='ew',padx=(12,0),pady=5); entry.focus_set()
        ttk.Button(frame,text='Selecionar vídeo…',command=lambda:self.browse(self.source,[('Vídeo','*.mp4 *.mov *.mkv *.webm *.avi'),('Todos','*.*')])).grid(row=2,column=2,padx=(8,0))
        self.advanced=tk.BooleanVar(value=False)
        ttk.Checkbutton(frame,text='Opções avançadas / vídeo local',variable=self.advanced,command=self.toggle_details).grid(row=3,column=0,columnspan=3,sticky='w',pady=5)
        self.details=ttk.Frame(frame); self.details.grid(row=4,column=0,columnspan=3,sticky='ew'); self.details.columnconfigure(1,weight=1)
        for row,label,var in [(0,'Nome da edição (opcional)',self.name),(1,'Créditos JSON (opcional)',self.credits)]:
            ttk.Label(self.details,text=label).grid(row=row,column=0,sticky='w',pady=5)
            ttk.Entry(self.details,textvariable=var).grid(row=row,column=1,columnspan=2 if row!=1 else 1,sticky='ew',padx=(12,0),pady=5)
        ttk.Button(self.details,text='Procurar…',command=lambda:self.browse(self.credits,[('JSON','*.json'),('Todos','*.*')])).grid(row=1,column=2,padx=(8,0))
        self.details.grid_remove()
        ttk.Checkbutton(frame,text='Agendar vídeo principal e Short no YouTube após a revisão',variable=self.publish).grid(row=6,column=0,columnspan=3,sticky='w',pady=8)
        controls=ttk.Frame(frame); controls.grid(row=7,column=0,columnspan=3,sticky='ew',pady=(6,12))
        self.start_btn=ttk.Button(controls,text='Iniciar produção',command=self.start); self.start_btn.pack(side='left',padx=(0,8))
        self.resume_btn=ttk.Button(controls,text='Retomar job',command=self.resume); self.resume_btn.pack(side='left',padx=(0,8))
        ttk.Button(controls,text='Cancelar',command=self.cancel).pack(side='left',padx=(0,8))
        self.tray=None
        if os.name=='nt':
            from windows_tray import ICON_PATH, TrayIcon
            root.iconbitmap(default=str(ICON_PATH))
            try: self.tray=TrayIcon()
            except OSError: pass
        root.protocol('WM_DELETE_WINDOW',self.close_window)
        if self.tray:
            ttk.Button(controls,text='Minimizar para a bandeja',command=self.hide_window).pack(side='left',padx=(0,8))
        ttk.Button(controls,text='Abrir exports',command=lambda:os.startfile(ROOT/'exports')).pack(side='right')
        ttk.Button(controls,text='Abrir mídia',command=self.open_media).pack(side='right',padx=(0,8))
        ttk.Label(frame,text='Job').grid(row=8,column=0,sticky='w')
        self.jobs=ttk.Combobox(frame,textvariable=self.job,state='readonly'); self.jobs.grid(row=8,column=1,sticky='ew',padx=(12,0))
        ttk.Button(frame,text='Abrir pendências',command=self.open_job).grid(row=8,column=2,padx=(8,0))
        self.status=tk.StringVar(value='Pronto para iniciar.')
        ttk.Label(frame,textvariable=self.status,wraplength=740).grid(row=9,column=0,columnspan=3,sticky='w',pady=(12,5))
        self.progress=ttk.Progressbar(frame,maximum=100); self.progress.grid(row=10,column=0,columnspan=3,sticky='ew')
        self.activity=tk.StringVar(value='Nenhuma etapa em execução')
        ttk.Label(frame,textvariable=self.activity,font=('Segoe UI',12,'bold'),wraplength=820).grid(row=11,column=0,columnspan=3,sticky='w',pady=(12,4))
        self.tokens=tk.StringVar(value='Codex: consumo de tokens ainda não registrado')
        ttk.Label(frame,textvariable=self.tokens,wraplength=820).grid(row=12,column=0,columnspan=3,sticky='w',pady=(0,8))
        log_frame=ttk.Frame(frame); log_frame.grid(row=13,column=0,columnspan=3,sticky='nsew'); frame.rowconfigure(13,weight=1)
        log_frame.columnconfigure(0,weight=1); log_frame.rowconfigure(0,weight=1)
        self.log=tk.Text(log_frame,height=12,wrap='word',state='disabled',font=('Consolas',10),padx=8,pady=8)
        self.log.grid(row=0,column=0,sticky='nsew')
        scrollbar=ttk.Scrollbar(log_frame,orient='vertical',command=self.log.yview); scrollbar.grid(row=0,column=1,sticky='ns'); self.log.configure(yscrollcommand=scrollbar.set)
        self.log.tag_configure('Python local',foreground='#166b40',font=('Consolas',10,'bold'))
        self.log.tag_configure('Codex',foreground='#205ab0',font=('Consolas',10,'bold'))
        self.refresh_jobs(); root.after(700,self.tick)

    def hide_window(self):
        if self.tray and self.tray.visible:
            self.root.withdraw()
        else:
            self.root.iconify()

    def show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def close_window(self):
        if self.tray: self.tray.close()
        self.root.destroy()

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

    def note(self,identifier,text):
        self.messages.setdefault(identifier,[]).append((datetime.now().timestamp(),'Python local',text))

    def show_log(self,identifier,entries):
        lines=sorted([*entries,*self.messages.get(identifier,[])])
        key=(identifier,lines)
        if key==self.displayed_log: return
        self.displayed_log=key
        self.log.configure(state='normal'); self.log.delete('1.0','end')
        for at,actor,message in lines:
            self.log.insert('end',datetime.fromtimestamp(at).strftime('%H:%M:%S')+'  ')
            self.log.insert('end',actor,actor)
            self.log.insert('end','  '+message+'\n')
        self.log.see('end'); self.log.configure(state='disabled')

    def launch(self,identifier,actions):
        if self.running: return
        self.running=True; self.job.set(identifier); self.start_btn.configure(state='disabled'); self.resume_btn.configure(state='disabled')
        if actions[0][0]=='derive-short':
            self.short_job=identifier; self.short_started=datetime.now().timestamp(); self.note(identifier,'Gerando Short a partir da edição principal.')
        elif actions[0][0]=='resume': self.note(identifier,'Retomada solicitada.')
        def task():
            completed_job=identifier
            try:
                for args in actions:
                    result=command(*args)
                    if result.returncode:
                        self.events.put(('log',(identifier,brief_error(result.stderr or result.stdout) or 'Falha ao executar o comando.')))
                        break
                    if args[0]=='derive-short': self.events.put(('log',(identifier,'Short local concluído.')))
                    elif args[0] in ('run','resume'):
                        try: completed_job=json.loads(result.stdout).get('id',identifier)
                        except (ValueError,AttributeError): pass
                self.events.put(('done',completed_job))
            except Exception as exc:
                self.events.put(('log',(identifier,str(exc)))); self.events.put(('done',identifier))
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
        identifier,args=production_request(source_flag,source,base,self.name.get().strip(),self.publish.get())
        if self.credits.get().strip(): args.extend(['--credits',self.credits.get().strip().strip('"')])
        self.launch(identifier,[args,['run','--job',identifier]])

    def resume(self):
        if self.job.get(): self.launch(self.job.get(),[['resume','--job',self.job.get()]])

    def cancel(self):
        identifier=self.job.get()
        if identifier and (JOBS/identifier/'state.json').exists():
            def request():
                try:
                    result=command('cancel','--job',identifier)
                    message='Cancelamento solicitado.' if not result.returncode else result.stderr.strip()
                except Exception as exc: message=str(exc)
                self.events.put(('log',(identifier,message)))
            threading.Thread(target=request,daemon=True).start()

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
        save_json(path,dialog.result)
        self.launch(identifier,[['resume','--job',identifier]])
        return True

    def tick(self):
        # Native window callbacks run inside Tk's Windows message dispatch.
        # Apply their actions here, outside that callback.
        action=self.tray.take_action() if self.tray else None
        if action=='menu': action=self.tray.menu()
        if action=='quit':
            self.close_window()
            return
        if action=='show': self.show_window()
        try:
            self.poll()
        except (OSError,ValueError,KeyError) as exc:
            self.status.set('Atualização temporariamente indisponível: '+brief_error(exc))
        finally:
            # The worker replaces JSON checkpoints atomically. A transient
            # file/read error must never disable future GUI updates.
            self.root.after(700,self.tick)

    def poll(self):
        while True:
            try: kind,value=self.events.get_nowait()
            except queue.Empty: break
            if kind=='log': self.note(*value)
            else:
                if self.short_job==value: self.short_job=None; self.short_started=None
                self.running=False; self.start_btn.configure(state='normal'); self.resume_btn.configure(state='normal'); self.refresh_jobs()
                if value in self.jobs['values']: self.job.set(value)
                if (JOBS/value/'state.json').is_file() and self.collect_credits(value): continue
                result=ROOT/'midia'/value/'publication-result.local.json'
                if result.exists() and value not in self.asked:
                    data=json.loads(result.read_text(encoding='utf8'))
                    if data.get('status')=='scheduled' and data.get('offer_short'):
                        self.asked.add(value)
                        if messagebox.askyesno('Vídeo programado','Quer criar um Short de até um minuto desta edição?'):
                            self.launch(value,[['derive-short','--job',value]])
        identifier=self.job.get(); path=JOBS/identifier/'state.json'
        if identifier and path.exists():
            try:
                state=json.loads(path.read_text(encoding='utf8')); stages=state.get('stages',{})
                successor=state.get('revision_job')
                if successor:
                    successor_state=JOBS/successor/'state.json'
                    if successor_state.is_file():
                        linked=json.loads(successor_state.read_text(encoding='utf8'))
                        if self.running or linked.get('status') in ('queued','running','retryable_error'):
                            self.refresh_jobs(); self.job.set(successor); return
                media=ROOT/'midia'/identifier
                next_stage,done,percent=production_progress(path.parent,state,media)
                self.progress['value']=percent
                record=stages.get(next_stage,{}) if next_stage else {}
                status=state['status']; status_label=STATES.get(status,status)
                stage_label=LABELS.get(next_stage,'Concluído')
                if self.short_job==identifier:
                    status_label='Executando'; stage_label='Shorts'
                text=f'{status_label} — {stage_label} · {percent}% geral ({done}/{len(STAGES)} etapas)'
                if self.tray:
                    self.tray.update(f'Editor IA · {percent}% geral\n{stage_label} — {status_label}')
                if record.get('error') and record.get('status')!='running': text+='\n'+brief_error(record['error'])
                if status=='blocked' and next_stage in ('render','review'):
                    review_name='preview-review.local.json' if next_stage=='render' else 'review.local.json'
                    review_path=ROOT/'midia'/identifier/review_name
                    if review_path.is_file():
                        review=json.loads(review_path.read_text(encoding='utf8'))
                        if review.get('decision') in ('targeted_revision','human_review'):
                            issues=review.get('issues',[])
                            text+='\nRevisão pendente · '+(brief_error(issues[0]) if issues else 'Consulte as pendências.')
                self.status.set(text)
                entries,activity,tokens=snapshot(path.parent,state,self.short_started if self.short_job==identifier else None,media)
                self.activity.set(activity); self.tokens.set(tokens); self.show_log(identifier,entries)
            except (OSError,ValueError,KeyError): pass
        else:
            self.status.set('Criando produção…' if self.running else 'Pronto para iniciar.')
            self.progress['value']=0; self.activity.set('Python local — Preparando a fila' if self.running else 'Nenhuma etapa em execução')
            self.tokens.set('Codex: consumo de tokens ainda não registrado'); self.show_log(identifier,[])
            if self.tray:
                self.tray.update('Editor IA · 0% geral\nPreparando a fila' if self.running else 'Editor IA · Pronto para iniciar')


def main():
    if sys.argv[1:2]==['--start-file']:
        sys.exit(start_file(sys.argv[2:]))
    if len(sys.argv)==3 and sys.argv[1]=='--self-test':
        python,env=production_environment(ROOT)
        help_result=command('--help')
        report={'version':'0.6.4','root':str(ROOT),'pipeline':help_result.returncode==0,'tk':tk.Tcl().eval('info patchlevel'),
                'python':python,'powershell':powershell(),
                'tools':{name:executable(name,env['PATH']) for name in ('ffmpeg','ffprobe','curl','codex')}}
        Path(sys.argv[2]).write_text(json.dumps(report),encoding='utf8')
        if help_result.returncode: sys.exit(help_result.returncode)
        return
    root=tk.Tk(); Launcher(root); root.mainloop()


if __name__=='__main__': main()
