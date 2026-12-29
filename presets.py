"""Preset values are copied only into the selected local slot."""
SPECTRUM = ('#1335b5','#a243ec','#ff2020','#ffdf00','#17d75a','#43a3ec')
ZONES = ('#ff0000','#00ff00','#0000ff')
PRESETS = {
    'Rot': ('#ff0000',0,100,100),
    'Grün': ('#00ff00',0,100,100),
    'Blau': ('#0000ff',0,100,100),
    'Eisblau': ('#43a3ec',0,85,100),
    'Violett': ('#a243ec',0,85,100),
    'Bernstein': ('#ff9200',0,70,100),
    'Weiß': ('#ffffff',0,65,100),
    'Nachtlicht': ('#ff6428',0,12,100),
    'Atmen · Türkis': ('#00ffbf',1,85,90),
    'Puls · Rot': ('#ff1800',1,85,200),
    'Regenbogen': (SPECTRUM,3,85,200),
    'Welle · Spektrum': (SPECTRUM,4,85,200),
    'Nordlicht': (('#04265a','#00ffaf','#28dbff','#584cff','#b354ff','#156ecb'),4,80,120),
    'Sonnenuntergang': (('#ffb400','#ff5900','#ff144e','#bc18bd','#6410cc','#e62a6e'),4,80,110),
    'Feuer und Eis': (('#ff2700','#8b29ff','#00cfff'),0,100,100),
    'Aus': ('#000000',2,0,100),
}

def isolate():
    """Three distinct packets held for 1.7, 1.7 and 1.6 seconds."""
    return ';'.join(','.join('#ffffff' if j==i//17 else '#000000'
                             for j in range(3)) for i in range(50))

def pulse(phase):
    import math
    return .5+.5*math.sin(phase*math.pi/20)

def compare_tempo():
    """25 samples per half. Start at the minimum of each pulse."""
    frames=[]
    for i in range(50):
        speed=128 if i<25 else 256
        level=round(190*pulse((i%25)/10/.08*speed/100-10))
        frames.append(f'#00{level:02x}00')
    return ';'.join(frames)
