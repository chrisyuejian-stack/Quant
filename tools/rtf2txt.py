import sys,re
s=open(sys.argv[1],'rb').read().decode('latin-1')
i=s.index('\\f0\\fs24')           # 正文起点，之前是字体/颜色表
n=len(s); out=[]; skip=0; j=i
while j<n:
    c=s[j]
    if c=='\\':
        j+=1; c=s[j]
        if c in '\\{}': out.append(c); j+=1
        elif c in '\r\n': out.append('\n'); j+=1
        elif c=="'":
            out.append(bytes([int(s[j+1:j+3],16)]).decode('cp1252')); j+=3
        elif c.isalpha():
            k=j
            while k<n and s[k].isalpha(): k+=1
            w=s[j:k]; m=re.match(r'-?\d+',s[k:])
            num=None
            if m: num=int(m.group()); k+=len(m.group())
            if k<n and s[k]==' ': k+=1
            if w=='u': out.append(chr(num+65536 if num<0 else num))
            elif w=='tab': out.append('\t')
            elif w in ('par','line'): out.append('\n')
            j=k
        else: j+=1
    elif c in '{}': j+=1
    elif c in '\r\n': j+=1          # RTF 里裸换行没有语义，真正的换行是 "\" + 换行
    else: out.append(c); j+=1
open(sys.argv[2],'w',encoding='utf-8').write(''.join(out).rstrip()+'\n')
