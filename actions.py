"""Finite mouse actions. No keyboard capture, shell commands or repeats."""
from collections import deque

BUTTONS = (275,276,274)
PRESETS = ('Ctrl+C','Ctrl+V','Ctrl+Z','Ctrl+Shift+Z','Ctrl+S','Ctrl+F','Ctrl+T','Ctrl+W','Alt+Tab')
MODS = {'Ctrl':29,'Alt':56,'Shift':42,'Meta':125}
KEYS = dict(zip('1234567890',range(2,12)))
for letters,start in [('QWERTZUIOP',16),('ASDFGHJKL',30),('YXCVBNM',44)]:
    KEYS.update(zip(letters,range(start,start+len(letters))))
KEYS.update({'Space':57,'Esc':1,'Tab':15,'Return':28,'Enter':96,'Backspace':14,
             'Left':105,'Right':106,'Up':103,'Down':108,'Home':102,'End':107,
             'PgUp':104,'PgDown':109,'Ins':110,'Del':111,'F11':87,'F12':88})
KEYS.update({f'F{i}':58+i for i in range(1,11)})


def chord(text):
    *mods,key = text.split('+')
    if key not in KEYS or len(set(mods))!=len(mods) or not set(mods)<=MODS.keys():
        raise ValueError(f'Kürzel {text} nicht unterstützt. Pro Schritt nur ein Kürzel (DE).')
    return [MODS[m] for m in mods]+[KEYS[key]]


def compile_actions(bindings, steps, buttons=BUTTONS):
    actions = {}
    for button,mode in zip(buttons,bindings):
        if mode in (1,2,4):
            actions[button] = {1:'next',2:'prev',4:'profile'}[mode]
        elif mode == 3:
            if not 1 <= len(steps) <= 32:
                raise ValueError('Bitte zuerst 1 bis 32 Makroschritte anlegen.')
            actions[button] = [(chord(key),ms) for key,ms in steps]
        elif mode >= 5:
            actions[button] = [(chord(PRESETS[mode-5]),0)]
    return actions


class Playback:
    def __init__(self,actions):
        self.actions = {int(k):v for k,v in actions.items()}
        self.pending = deque()
        self.due = 0

    def button(self,code,value,now,notify):
        action = self.actions.get(code)
        if not action:
            return False
        if value == 0:
            if isinstance(action,str):
                notify(action)
            elif not self.pending and now >= self.due:
                self.pending.extend(action)
        return True

    def tick(self,now,keyboard):
        if self.pending and now >= self.due:
            keys,delay = self.pending.popleft()
            for code in keys:
                keyboard.write(1,code,1)
            keyboard.syn()
            for code in reversed(keys):
                keyboard.write(1,code,0)
            keyboard.syn()
            self.due = now + delay/1000
