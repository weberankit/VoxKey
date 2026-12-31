#!/usr/bin/python3
"""TinyASR live dictation for Ubuntu GNOME."""
import queue
import os, sys, json, time, threading, subprocess as sp, fcntl, shutil, select
from pathlib import Path
import gi
gi.require_version('IBus','1.0')
gi.require_version('Gtk','3.0')
from gi.repository import Gio, GLib, IBus
os.umask(0o077)
home=Path.home()
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base/'venv/lib/python3.12/site-packages'))
def notice(msg):
    print(msg,flush=True)
    sp.Popen(['notify-send','VoiceKeys',msg])
def model_info():
    return ('hi-mr-ur','hi-Deva') if (base/'language').read_text().strip()=='hi' else ('en-ru-uk','en')
def load(path):
    import tinyasr
    return tinyasr.Model(path,threads=4,offline=True)
def decode(model,lang,blocks,update):
    import tinyasr
    count=0
    def emit(events):
        for event in events:
            final=isinstance(event,tinyasr.Commit)
            if isinstance(event,tinyasr.Language):continue
            words=event.words if final else event.open+event.tail
            value=''.join((' ' if i and not w.join else '')+w.text for i,w in enumerate(words))
            update(value,final)
    stream=model.stream(language=lang)
    try:
        for block in blocks:
            if count+len(block)>295*32000:
                emit(stream.finish())
                stream=model.stream(language=lang)
                count=0
            emit(stream.push(block))
            count+=len(block)
        emit(stream.finish())
    finally:stream.close()
def holding():
    token=os.environ.get("TINY_X_TOKEN")
    if not token:return True
    try:return Path("/run/voicekeys-x/held").read_text().strip()==token
    except OSError:return False

def capture(mode):
    pending=queue.Queue(maxsize=800)
    def read_audio():
        try:
            for block in read_device(mode):
                pending.put(block,timeout=2)
        except Exception as exc:
            pending.put(exc)
        finally:
            pending.put(None)
    threading.Thread(target=read_audio,daemon=True).start()
    while True:
        item=pending.get()
        if item is None:return
        if isinstance(item,Exception):raise item
        yield item

def read_device(mode):
    device='@DEFAULT_MONITOR@' if mode=='audio' else '@DEFAULT_SOURCE@'
    if not holding() or stop.exists():return
    proc=sp.Popen(['parec','--raw','--device='+device,'--channels=1','--rate=16000','--format=s16le','--latency-msec=60'],stdout=sp.PIPE)
    try:
        start=time.monotonic()
        buf=b''
        while holding() and not stop.exists() and time.monotonic()-start<(3600 if mode=='audio' else 600):
            if not select.select([proc.stdout],[],[],.025)[0]:continue
            data=os.read(proc.stdout.fileno(),5120)
            if not data:raise RuntimeError('Audio capture unavailable')
            buf+=data
            while len(buf)>=5120:
                yield buf[:5120]
                buf=buf[5120:]
        if buf:yield buf[:len(buf)//2*2]
        # Give speech detection enough silence to finalize the last phrase.
        for _ in range(9):yield bytes(5120)
    finally:
        proc.terminate()
        proc.wait()
class VoiceEngine(IBus.Engine):
    __gtype_name__='TinyVoiceEngine'
    def do_focus_in(self):
        session.engine=self
    def do_enable(self):
        session.engine=self
    def do_focus_out(self):
        if session.engine is self:
            session.engine=None
            if session.started:session.detach()
    def do_disable(self):
        if session.engine is self:
            session.engine=None
            if session.started:session.detach()
    def do_set_content_type(self,purpose,hints):
        if purpose in (IBus.InputPurpose.PASSWORD,IBus.InputPurpose.PIN):
            session.detach()
            stop.touch()
    def do_process_key_event(self,key,code,state):
        if key==IBus.KEY_Escape:
            session.cancel=True
            stop.touch()
            self.hide_preedit_text()
            return True
        return False
class Inline:
    """Commit a stable prefix and show the remaining words as editable composition."""
    def __init__(self):
        self.sent=[]
        self.previous=[]
    def split(self,value,final,space):
        import re
        words=value.split()
        n=len(self.sent)
        end=n
        norm=lambda w: re.sub(r'[.,!?:;।]+$','',w).casefold()
        same=list(map(norm,words[:n]))==list(map(norm,self.sent))
        if final:
            end=len(words)
        elif same:
            while (end<len(words)-1 and end<len(self.previous)
                   and words[end]==self.previous[end]):
                end+=1
        # Never erase text in the app. If recognition revised an earlier word,
        # look for the last stable word before adding the remaining phrase.
        if n and not same:
            matches=[i+1 for i,w in enumerate(words) if norm(w)==norm(self.sent[-1])]
            if matches:n=min(matches,key=lambda i:abs(i-n))
            if not final:end=n
        lead=' ' if self.sent or space else ''
        insert=lead+' '.join(words[n:end]) if end>n else ''
        if final and n and n<=len(words) and words[n-1].startswith(self.sent[-1]):
            extra=words[n-1][len(self.sent[-1]):]
            if extra and all(ch in '.,!?:;।' for ch in extra):insert=extra+insert
        draft='' if final or end>=len(words) else (' ' if end or space else '')+' '.join(words[end:])
        if final:
            self.sent=[]
            self.previous=[]
        else:
            if end>n:self.sent=words[:end]
            self.previous=words
        return insert,draft

class Live:
    def __init__(self,mode):
        self.mode=mode
        self.engine=self.bus=self.previous=None
        self.started=self.cancel=self.detached=False
        self.text=''
        self.file=None
        self.inline=Inline()
        self.inserted=False
        self.loop=GLib.MainLoop()
    def attach(self):
        IBus.init()
        self.bus=IBus.Bus.new()
        if not self.bus.is_connected():return
        old=self.bus.get_global_engine()
        if old:self.previous=old.get_name()
        if not self.previous or self.previous=='voicekeys-live':return
        self.factory=IBus.Factory.new(self.bus.get_connection())
        self.factory.add_engine('voicekeys-live',VoiceEngine.__gtype__)
        comp=IBus.Component.new('org.freedesktop.IBus.TinyLive','Live voice','1','MIT','Local','','','')
        comp.add_engine(IBus.EngineDesc.new('voicekeys-live','Live voice','Speech','en','MIT','Local','','default'))
        if self.bus.register_component(comp):
            self.bus.set_global_engine_async('voicekeys-live',3000,None,self.attached,None)
    def attached(self,bus,result,*args):
        try:bus.set_global_engine_async_finish(result)
        except GLib.Error as error:print(error)
    def detach(self):
        self.detached=True
        self.engine=None
    def popup(self):
        from gi.repository import Gtk,Gdk
        self.window=Gtk.Window(type=Gtk.WindowType.POPUP)
        self.window.set_accept_focus(False)
        self.window.set_keep_above(True)
        self.window.set_default_size(640,108)
        label=self.label=Gtk.Label()
        label.set_line_wrap(True)
        label.set_max_width_chars(68)
        label.set_margin_start(16)
        label.set_margin_end(16)
        label.set_margin_top(12)
        label.set_margin_bottom(12)
        self.window.add(label)
        css=Gtk.CssProvider()
        css.load_from_data(b'window { background: #142331; } label {color:#fcfcfc; font: 17px Sans;}')
        Gtk.StyleContext.add_provider_for_screen(self.window.get_screen(),css,600)
        display=Gdk.Display.get_default()
        monitor=display.get_primary_monitor() or display.get_monitor(0)
        r=monitor.get_workarea()
        self.window.move(r.x+(r.width-640)//2,r.y+r.height-210)
        label.set_text('VoiceKeys  ·  Loading '+str(self.lang or 'Auto')+'…')
        self.window.show_all()
    def update(self,value,final):
        if self.cancel:return
        self.started=True
        suffix=(' ' if self.text and value else '')+value
        if self.mode=='mic' and self.engine and not self.detached:
            insert,draft=self.inline.split(value,final,bool(self.text))
            if insert or final:
                self.engine.update_preedit_text(IBus.Text.new_from_string(''),0,False)
            if insert:
                self.engine.commit_text(IBus.Text.new_from_string(insert))
                self.inserted=True
            if not final:
                self.engine.update_preedit_text(IBus.Text.new_from_string(draft),len(draft),bool(draft))
        if final:
            self.text+=suffix
            if self.file and suffix:
                with self.file.open('a') as fd:fd.write(suffix)
        if self.mode=='mic':return
        preview=self.text+('' if final else suffix)
        title='Computer audio  ·  Ctrl+Alt+K'
        self.label.set_text(title+'  ·  '+str(self.lang or 'auto')+'\n'+(preview[-145:] or 'Listening…'))
    def worker(self):
        try:
            blocks=capture(self.mode)
            if os.getenv('TINY_X_TOKEN'):
                import itertools
                first=next(blocks,None)
                if first is None:
                    GLib.idle_add(self.done,None)
                    return
                blocks=itertools.chain([first],blocks)
            model=load(self.path)
            if self.mode=='audio':GLib.idle_add(self.label.set_text,'Listening…')
            decode(model,self.lang,blocks,lambda *args:GLib.idle_add(self.update,*args))
            GLib.idle_add(self.done,None)
        except Exception as error:
            stop.touch()
            GLib.idle_add(self.done,str(error))
    def done(self,error):
        if self.engine:self.engine.hide_preedit_text()
        if error:notice(error)
        elif self.cancel:notice('Stopped')
        elif not self.text:notice('No speech detected')
        elif self.file:
            notice('Saved '+str(self.file))
            sp.Popen(['xdg-open',str(self.file)])
        else:
            # Keep a recoverable copy for apps that do not display IBus composition.
            try:
                sp.run(['wl-copy','--type','text/plain;charset=utf-8'],input=self.text.encode(),timeout=3,check=True)
                if not self.inserted or self.detached:notice('Dictation copied. Press Ctrl+V to paste.')
            except Exception:notice('Clipboard unavailable')
        GLib.timeout_add(180,self.restore)
    def restore(self):
        if self.previous and self.bus and self.bus.is_connected():
            active=self.bus.get_global_engine()
            if active and active.get_name()=='voicekeys-live':
                self.bus.set_global_engine_async(self.previous,1500,None,lambda *args:self.loop.quit(),None)
                GLib.timeout_add(1800,self.loop.quit)
                return
        self.loop.quit()
    def run(self):
        self.path,self.lang=model_info()
        if self.mode=='mic' and not os.getenv('TINY_X_TOKEN'):notice('Microphone on. Ctrl+Alt+J stops dictation.')
        if self.mode=='mic':self.attach()
        else:
            self.popup()
            folder=Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or home/'Documents')/'Transcripts'
            folder.mkdir(exist_ok=True,parents=True)
            self.file=folder/time.strftime('Audio-%Y%m%d-%H%M%S.txt')
        threading.Thread(target=self.worker,daemon=True).start()
        self.loop.run()
if __name__=='__main__':
    action=sys.argv[1] if len(sys.argv)>1 else 'help'
    if action in ('mic','audio'):
        runtime=Path(os.environ['XDG_RUNTIME_DIR'])/'voicekeys-live'
        runtime.mkdir(exist_ok=True)
        stop=runtime/(action+'.stop')
        lock=os.fdopen(int(os.environ['LIVE_LOCK']),'w') if sys.argv[2:]==['worker'] else (runtime/(action+'.lock')).open('w')
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            if os.getenv('TINY_X_TOKEN'):
                notice('Still finishing the previous dictation. Hold X again shortly.')
                sys.exit()
            stop.touch()
            sys.exit()
        if sys.argv[2:]!=['worker']:stop.unlink(missing_ok=True)
        os.environ['GDK_BACKEND']='x11' if os.getenv('DISPLAY') else 'wayland'
        if action=='mic' and sys.argv[2:]!=['worker']:
            IBus.init()
            bus=IBus.Bus.new()
            old=bus.get_global_engine() if bus.is_connected() else None
            proc=sp.run(['/usr/bin/python3',str(Path(__file__).resolve()),'mic','worker'],pass_fds=(lock.fileno(),),env=dict(os.environ,LIVE_LOCK=str(lock.fileno())))
            if old and bus.is_connected() and old.get_name()!='voicekeys-live':
                time.sleep(.18)
                active=bus.get_global_engine()
                if not active or active.get_name()=='voicekeys-live':
                    bus.set_global_engine(old.get_name())
            sys.exit(proc.returncode)
        session=Live(action)
        try:session.run()
        except Exception as e:notice(str(e));raise
    else:print('Use mic | audio')
