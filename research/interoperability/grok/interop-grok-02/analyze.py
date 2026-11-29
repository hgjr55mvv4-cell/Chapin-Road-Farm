import wave, struct, json, sys
with wave.open(sys.argv[1], 'rb') as w:
    assert w.getnchannels()==1 and w.getsampwidth()==2
    rate=w.getframerate(); data=w.readframes(w.getnframes())
x=struct.unpack('<'+'h'*(len(data)//2),data)
print(json.dumps(dict(rate=rate,frames=len(x),peak=max(map(abs,x)),nonzero=sum(v!=0 for v in x)),sort_keys=True))
