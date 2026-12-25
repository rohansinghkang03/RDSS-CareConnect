"""One final adaptation of fixed text; private values stay outside translation input."""
import re
import uuid
from conversation_context import current,target

def fallback_command_labels(reply):
    """Keep basic navigation readable when AI translation is unavailable or unchanged."""
    context=current.get()
    if not context or context['style']=='romanised':return reply
    language=context['language'].casefold()
    if language=='malay':
        heading='Taip arahan ini:'
        labels={'Main menu':'Menu utama','More commands':'Arahan lain','Previous application step':'Langkah permohonan sebelumnya','Previous resource menu':'Menu sumber sebelumnya','Previous profile screen':'Skrin profil sebelumnya','Buddy list':'Senarai rakan sokongan','Your accepted connections':'Hubungan yang telah diterima'}
    elif any(x in language for x in ['chinese','mandarin']):
        traditional='traditional' in language
        heading='可輸入以下指令：' if traditional else '可输入以下指令：'
        labels={'Main menu':'主選單' if traditional else '主菜单','More commands':'更多指令','Previous application step':'上一步申請' if traditional else '上一步申请','Previous resource menu':'上一級資源選單' if traditional else '上一级资源菜单','Previous profile screen':'上一頁個人資料' if traditional else '上一页个人资料','Buddy list':'支持夥伴名單' if traditional else '支持伙伴列表','Your accepted connections':'已接受的聯繫' if traditional else '已接受的联系'}
    elif language=='tamil':
        heading='இந்தக் கட்டளைகளைத் தட்டச்சு செய்யலாம்:'
        labels={'Main menu':'முதன்மை மெனு','More commands':'மேலும் கட்டளைகள்','Previous application step':'முந்தைய விண்ணப்பப் படி','Previous resource menu':'முந்தைய வளப் பட்டியல்','Previous profile screen':'முந்தைய சுயவிவரப் பக்கம்','Buddy list':'ஆதரவு நண்பர்கள் பட்டியல்','Your accepted connections':'ஏற்றுக்கொள்ளப்பட்ட இணைப்புகள்'}
    else:return reply
    body,separator,footer=reply.rpartition('Type these commands:')
    if not separator:return reply
    rows=[]
    for line in footer.splitlines():
        command,colon,label=line.partition(': ')
        rows.append(command+colon+labels.get(label,label) if colon else line)
    return body+heading+'\n'.join(rows)

def visible_choices(reply):
    """Avoid WhatsApp auto-list formatting without altering any protected user value."""
    context=current.get();values={};nonce=uuid.uuid4().hex
    protected=sorted((v for v in (context['protected'] if context else ()) if v),key=len,reverse=True)
    if protected:
        def mask(match):
            key='__CHOICE_'+nonce+'_'+str(len(values))+'__';values[key]=match[0];return key
        reply=re.sub('|'.join(re.escape(v) for v in protected),mask,reply)
    reply=fallback_command_labels(reply)
    reply=re.sub(r'(?m)^(\s*)(\d{1,3})\. ',r'\1\2) ',reply)
    if values:reply=re.sub('|'.join(re.escape(k) for k in values),lambda m:values[m[0]],reply)
    return reply

def render_reply(sender,reply):
    from chatbot import safe_adapt_message
    context=current.get()
    if not context or not context['language']:return visible_choices(reply)
    if context['language'].casefold()=='english' and context['style']=='standard':return visible_choices(reply)
    if context['fixed_localized'] and context['style']=='standard':return visible_choices(reply)
    protected=set(context['protected'])
    protected.update(re.findall(r"https?://[^\s]+|'[a-z][a-z0-9 -]{0,50}'|__PROFILE_[A-Z_]+__",reply))
    protected.update(re.findall(r'\b\d{1,2} [A-Za-z]+ \d{4}, \d{1,2}:\d{2} [AP]M SGT\b',reply))
    nonce=uuid.uuid4().hex[:8];values={};template=reply
    # One regex pass avoids recursively replacing caregiver-supplied marker-looking text.
    if protected:
        pattern='|'.join(re.escape(v) for v in sorted(protected,key=len,reverse=True))
        def replace(match):
            marker='__CC_'+nonce+'_'+str(len(values))+'__';values[marker]=match[0];return marker
        template=re.sub(pattern,replace,template)
    context['defer']=False
    try:translated=safe_adapt_message(template,target())
    except Exception:translated=template
    finally:context['defer']=True
    original_options=re.findall(r'^\s*(\d+)\.',template,re.M)
    from conversation_script import script_ok
    if (not isinstance(translated,str) or not translated.strip() or len(translated)>3900
        or any(translated.count(key)!=1 for key in values)
        or re.findall(r'^\s*(\d+)\.',translated,re.M)!=original_options
        or not script_ok(translated,context['language'],context['style'])):translated=template
    if values:
        translated=re.sub('|'.join(re.escape(k) for k in values),lambda m:values[m[0]],translated)
    return visible_choices(translated)
