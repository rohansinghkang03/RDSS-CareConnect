"""Supplied RDSS resources, complete links and bounded, reversible browsing."""
import base64
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).parent
PAGE_BUDGET=2700
CATEGORIES={'1':'RDSS support','2':'Caregiver and family wellbeing','3':'Financial and social support','4':'Urgent support','5':'Education and development','6':'Respite and home care','7':'Equipment and suppliers','8':'Medical and diagnosis information','9':'Patient support groups'}

def catalogue():return json.loads((ROOT/'resource_catalogue.json').read_text())['items']
def all_resources():return catalogue()+schemes()
def schemes():return json.loads((ROOT/'rdss_schemes.json').read_text())['items']
def get_resources_menu():
    from community_experience import enabled
    if not enabled():
        from legacy_resources import get_resources_menu as legacy_menu
        return legacy_menu()
    return 'CareConnect Resource Hub 📚\n\nTell me what you need, or choose one category:\n\n'+'\n'.join(k+'. '+v for k,v in CATEGORIES.items())

def group(item):
    text=(item.get('org','')+' '+item.get('cat','')).casefold()
    if item.get('kind')=='sup':return '7'
    if item.get('kind')=='psg':return '9'
    if item.get('kind')=='resp' or any(x in text for x in ['respite','home nursing','home medical','home personal']):return '6'
    if 'rdss' in text or 'rare disorders society' in text:return '1'
    if any(x in text for x in ['financial','fund','comcare','subsidy','social service offices']):return '3'
    if any(x in text for x in ['education','school','early intervention','development','employment']):return '5'
    if any(x in text for x in ['medical /','diagnosis','clinical trials']):return '8'
    return '2'

def safe_link(value):
    if not isinstance(value,str) or re.search(r'[\s<>"\x00-\x1f]',value):return False
    try:
        u=urlsplit(value)
        return u.scheme in {'http','https'} and bool(u.hostname) and not u.username and not u.password
    except ValueError:return False

def render_item(item,details=False):
    lines=[item['org'],item.get('what','')]
    if details:
        for key,label in [('elig','Who it is for'),('how','How to apply/contact')]:
            if item.get(key):lines.append(label+': '+item[key])
    labels=item.get('link_labels',[])
    lines.extend((labels[i]+': ' if i<len(labels) else '')+u for i,u in enumerate(item.get('links',[])) if safe_link(u))
    if item.get('checked'):lines.append('Source checked: '+item['checked'])
    return '\n'.join(x for x in lines if x)

def pages(items):
    result=[];current=[];size=0
    for item in items:
        length=len(render_item(item))+35
        if current and (size+length>PAGE_BUDGET or len(current)==3):result.append(current);current=[];size=0
        current.append(item);size+=length
    if current:result.append(current)
    return result or [[]]

def listing(items,page=0,title='Resources'):
    chunks=pages(items);page=max(0,min(int(page),len(chunks)-1))
    lines=[title+' 📚','Page '+str(page+1)+' of '+str(len(chunks))]
    if not items:lines.append('No matching entries found. Try another topic or type \'back\' for categories.')
    else:
        for item in chunks[page]:
            index=next((i+1 for i,x in enumerate(catalogue()) if x==item),None)
            lines.append(render_item(item)+(f"\nFor eligibility and how to apply, type 'resource {index}'." if index else ''))
        navigation=[]
        if page+1<len(chunks):navigation.append("'more' for the next page")
        if page:navigation.append("'previous' for the previous page")
        if navigation:lines.append('Type '+', or '.join(navigation)+'.')
        else:lines.append('You have reached the end of this list.')
    return '\n\n'.join(lines)

def rdss_menu():return 'RDSS support 💜\n\nChoose one topic:\n\n1. Financial schemes\n2. Psychosocial and emotional support\n3. All RDSS resources'
def emotional_menu():return 'What kind of emotional support would help you? 💜\n\nChoose one topic:\n\n1. Counselling\n2. Siblings support\n3. Marriage counselling\n4. Other family and caregiver support'
def financial(page=0):
    return listing(schemes(),page,'RDSS financial schemes')+'\n\nForms and guides: supplied versions linked below each scheme. FY2027 amounts and dates will be added when RDSS supplies them.'

def get_resource_reply(choice,page=0):
    from community_experience import enabled
    if not enabled():
        from legacy_resources import get_resource_reply as legacy_reply
        return legacy_reply(choice)
    if choice=='4':
        from safety_support import information
        return information()
    if choice=='1':return rdss_menu()
    return listing([v for v in catalogue() if group(v)==choice],page,CATEGORIES.get(choice,'Resources'))

SYNONYMS={'money':'financial','duit':'financial','kewangan':'financial','bantuan kewangan':'financial','钱':'financial','经济':'financial','經濟':'financial','பணம்':'financial','நிதி':'financial',
 'school':'education','sekolah':'education','学校':'education','學校':'education','பள்ளி':'education',
 'caregiving break':'respite','rehat':'respite','喘息':'respite','临时照护':'respite','臨時照護':'respite','ஓய்வு':'respite',
 'kaunseling':'counselling','counseling':'counselling','心理咨询':'counselling','心理諮詢':'counselling','ஆலோசனை':'counselling',
 'perkahwinan':'marriage','婚姻':'marriage','திருமண':'marriage','adik beradik':'siblings','兄弟姐妹':'siblings',
 'peralatan':'equipment','设备':'equipment','設備':'equipment','உபகரண':'equipment','diagnosa':'diagnosis','诊断':'diagnosis','診斷':'diagnosis',
 'penjaga':'caregiver','照顾者':'caregiver','照顧者':'caregiver','பராமரிப்பாளர்':'caregiver','terapi':'therapy','治疗':'therapy','治療':'therapy',
 'penyakit jarang':'rare disease','罕见病':'rare disease','罕見病':'rare disease'}
STOPWORDS=set('can you the for and with need help please show about some where find resources resource careconnect could would how does want looking there available services service support information i me my to a of is have get finding saya perlukan bantuan ingin mahu boleh nak tolong carikan'.split())
def ranked(message):
    text=unicodedata.normalize('NFKC',message).casefold()[:1500]
    for term,value in SYNONYMS.items():
        if term in text:text+=' '+value
    words=set(re.findall(r'[a-z]{3,}',text))-STOPWORDS
    ranked_items=[]
    for index,item in enumerate(all_resources()):
        title=(item['org']+' '+item.get('cat','')).casefold()
        content=' '.join(str(item.get(k,'')) for k in ['org','cat','what','stage','tags']).casefold()
        score=sum((4 if re.search(r'\b'+re.escape(word)+r'\b',title) else 1) for word in words if re.search(r'\b'+re.escape(word)+r'\b',content))
        if score:ranked_items.append((score,index,item))
    ranked_items.sort(key=lambda x:(-x[0],x[1]))
    seen=set();result=[]
    for _,_,item in ranked_items:
        key=(item['org'],tuple(item.get('links',[])))
        if key not in seen:seen.add(key);result.append(item)
    return result

def search(message,page=0):return listing(ranked(message),page,'Search results')
def result_state(items,page=0):
    all_items=all_resources();ids=[all_items.index(x) for x in items]
    encoded=base64.urlsafe_b64encode(bytes(ids)).decode().rstrip('=')
    return 'resources_results_'+(encoded or '-')+'_'+str(page)
def state_items(state):
    encoded=state.split('_')[2]
    if encoded=='-':return []
    indices=base64.urlsafe_b64decode(encoded+'='*((-len(encoded))%4));items=all_resources()
    return [items[i] for i in indices if i<len(items)]
def start_search(sender,message):
    from database import update_user
    items=ranked(message);update_user(sender,state=result_state(items));return listing(items,0,'Search results')

def handle(sender,text,state):
    from community_experience import enabled
    if not enabled() or not state.startswith('resources_'):return None
    from database import update_user
    command=text.strip().casefold().rstrip(' .,!。！')
    command={'next':'more','lagi':'more','seterusnya':'more','下一页':'more','下一頁':'more','அடுத்து':'more','sebelumnya':'previous','上一页':'previous','上一頁':'previous','முந்தைய':'previous'}.get(command,command)
    if command in {'menu','main','profile','status','my status','language','ai chat','help'}:return None
    def move(new_state,reply):update_user(sender,state=new_state);return reply
    if command=='back':
        if state.startswith('resources_item_'):
            previous=base64.urlsafe_b64decode(state.split('_',3)[3]).decode()
            return move(previous,current_screen(previous))
        if state=='resources_menu':return None
        if state in {'resources_rdss_menu','resources_category_1_0'}:return move('resources_menu',get_resources_menu())
        if state.startswith('resources_rdss_') or state=='resources_emotional_menu':return move('resources_rdss_menu',rdss_menu())
        return move('resources_menu',get_resources_menu())
    detail=re.fullmatch(r'resource\s+(\d{1,3})',command)
    if detail:
        index=int(detail[1])-1
        if 0<=index<len(catalogue()):
            previous=state if not state.startswith('resources_item_') else base64.urlsafe_b64decode(state.split('_',3)[3]).decode()
            encoded=base64.urlsafe_b64encode(previous.encode()).decode()
            return move('resources_item_'+str(index)+'_'+encoded,render_item(catalogue()[index],True))
        return 'Choose a resource number shown in the list.'
    if state=='resources_rdss_menu':
        command={'financial schemes':'1','financial':'1','skim kewangan':'1','bantuan kewangan':'1','经济援助':'1','財務援助':'1','நிதி உதவி':'1','psychosocial and emotional support':'2','emotional support':'2','sokongan emosi':'2','情绪支持':'2','情緒支援':'2','உணர்வு ஆதரவு':'2','all rdss resources':'3'}.get(command,command)
    if state=='resources_emotional_menu':
        command={'counselling':'1','counseling':'1','kaunseling':'1','心理咨询':'1','心理諮詢':'1','siblings support':'2','sokongan adik beradik':'2','兄弟姐妹':'2','marriage counselling':'3','kaunseling perkahwinan':'3','婚姻咨询':'3','婚姻諮詢':'3'}.get(command,command)
    if state=='resources_rdss_menu':
        if command=='1':return move('resources_rdss_financial_0',financial())
        if command=='2':return move('resources_emotional_menu',emotional_menu())
        if command=='3':return move('resources_rdss_all_0',listing([x for x in catalogue() if group(x)=='1'],0,'All RDSS resources'))
    elif state=='resources_emotional_menu' and command in {'1','2','3','4'}:
        topic={'1':'counselling','2':'siblings','3':'marriage counselling','4':'caregiver family'}[command]
        items=ranked(topic)
        rdss=[x for x in catalogue() if group(x)=='1' and 'programmes' in x['org'].casefold()]
        if command in {'2','3'}:items=rdss
        if not items:items=rdss
        unique=[];seen=set()
        for item in items:
            key=(item['org'],tuple(item.get('links',[])))
            if key not in seen:unique.append(item);seen.add(key)
        items=unique
        update_user(sender,state=result_state(items))
        heading={'1':'Counselling','2':'Siblings support','3':'Marriage counselling','4':'Family and caregiver support'}[command]
        return heading+' 💜\n\nTo ask RDSS about '+heading.casefold()+', use the Programmes & Services page:\nhttps://rdss.org.sg/programs-services/\n\n'+listing(items,0,heading)
    elif state=='resources_menu' and command in CATEGORIES:
        if command=='1':return move('resources_rdss_menu',rdss_menu())
        return move('resources_category_'+command+'_0',get_resource_reply(command))
    if command in {'more','previous'}:
        direction=1 if command=='more' else -1
        old_page=int(state.rsplit('_',1)[1]) if state.rsplit('_',1)[-1].isdigit() else 0
        if state.startswith('resources_results_'):items=state_items(state);title='Search results'
        elif state.startswith('resources_rdss_financial_'):items=schemes();title='RDSS financial schemes'
        elif state.startswith('resources_rdss_all_'):items=[x for x in catalogue() if group(x)=='1'];title='All RDSS resources'
        elif state.startswith('resources_category_'):
            key=state.split('_')[2]
            if key=='4':return get_resource_reply('4')
            items=[x for x in catalogue() if group(x)==key];title=CATEGORIES.get(key,'Resources')
        else:return 'Choose a category first.\n\n'+get_resources_menu()
        page=max(0,min(old_page+direction,len(pages(items))-1))
        new_state=state.rsplit('_',1)[0]+'_'+str(page)
        return move(new_state,financial(page) if state.startswith('resources_rdss_financial_') else listing(items,page,title))
    if command in CATEGORIES:
        if command=='1':return move('resources_rdss_menu',rdss_menu())
        return move('resources_category_'+command+'_0',get_resource_reply(command))
    return start_search(sender,text)


def current_screen(state):
    if state.startswith('resources_item_'):
        return render_item(catalogue()[int(state.split('_',3)[2])],True)
    if state=='resources_rdss_menu':return rdss_menu()
    if state=='resources_emotional_menu':return emotional_menu()
    if state.startswith('resources_rdss_financial_'):return financial(int(state.rsplit('_',1)[1]))
    if state.startswith('resources_rdss_all_'):return listing([x for x in catalogue() if group(x)=='1'],int(state.rsplit('_',1)[1]),'All RDSS resources')
    if state.startswith('resources_results_'):return listing(state_items(state),int(state.rsplit('_',1)[1]),'Search results')
    if state.startswith('resources_category_'):return get_resource_reply(state.split('_')[2],int(state.rsplit('_',1)[1]))
    return get_resources_menu()
