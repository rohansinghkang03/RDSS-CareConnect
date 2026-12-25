"""Split long WhatsApp text at readable boundaries without changing its contents."""
def parts(text,limit=3800):
    if not isinstance(text,str) or not text:raise ValueError('Reply must be nonempty text')
    if limit<2:raise ValueError('Text limit is too small')
    result=[]
    while len(text.encode('utf-16-le'))//2>limit:
        cut=min(len(text),limit)
        while len(text[:cut].encode('utf-16-le'))//2>limit:cut-=1
        boundary=max(text.rfind('\n\n',0,cut),text.rfind('\n',0,cut))
        if boundary<cut//3:boundary=text.rfind(' ',0,cut)
        if boundary>cut//3:cut=boundary+1
        result.append(text[:cut]);text=text[cut:]
    if text:result.append(text)
    return result
