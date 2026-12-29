def next_slot(index,delta,mask):
    for step in range(1,7):
        i=(index+step*delta)%6
        if mask & (1<<i):
            return i
    raise ValueError('Keine aktive Stufe')
