#!/usr/bin/python3
import shlex, sys
from pathlib import Path
from gi.repository import Gio
schema='org.gnome.settings-daemon.plugins.media-keys'
root='/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/'
def norm(s):
    return s.lower().replace('<primary>','<control>').replace('<ctrl>','<control>').replace('<alt><control>','<control><alt>')
def configure(remove=False):
    settings=Gio.Settings.new(schema)
    paths=settings.get_strv('custom-keybindings')
    def slot(p):return Gio.Settings.new_with_path(schema+'.custom-keybinding',p)
    script=Path(__file__).resolve().with_name('live.py')
    for mode,name,key in [('mic','Dictate','j'),('audio','Caption computer audio','k')]:
        path=root+'voicekeys-'+mode+'/'
        obj=slot(path)
        command=shlex.join(['/usr/bin/python3',str(script),mode])
        if obj.get_string('command') not in ('',command):continue
        if remove:
            if path in paths:paths.remove(path)
            for field in ['command','name','binding']:obj.reset(field)
        elif path not in paths:
            binding='<Control><Alt>'+key
            if any(norm(slot(other).get_string('binding'))==norm(binding) for other in paths):
                print('Shortcut already taken. Set a custom key in Settings > Keyboard for',command)
                binding=''
            for field,value in [('command',command),('name','VoiceKeys | '+name),('binding',binding)]:
                if not obj.set_string(field,value):raise RuntimeError('GNOME refused shortcut')
            paths.append(path)
    if not settings.set_strv('custom-keybindings',paths):raise RuntimeError('Shortcuts are locked')
    Gio.Settings.sync()
if __name__=='__main__':configure('--remove' in sys.argv)
