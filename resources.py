"""Supplied RDSS catalogue. Provider eligibility remains a provider decision."""
import json,re
from pathlib import Path

def catalogue():return json.loads((Path(__file__).parent/'resource_catalogue.json').read_text())['items']
def get_resources_menu():
    from community_experience import enabled
    if not enabled():
        from legacy_resources import get_resources_menu as legacy_menu
        return legacy_menu()
    return "CareConnect Resource Hub 📚\n\nTell me what you need, or choose a category:\n\n1. RDSS support\n2. Caregiver and family wellbeing\n3. Financial and social support\n4. Urgent support\n5. Education and development\n6. Respite and home care\n7. Equipment and suppliers\n\nType 'menu' for the main menu."

def group(item):
    text=(item.get('org','')+' '+item.get('cat','')).lower()
    if item.get('kind')=='sup':return '7'
    if item.get('kind')=='resp' or any(x in text for x in ['respite','home nursing','home medical','home personal']):return '6'
    if any(x in text for x in ['financial','fund','comcare','subsidy','social service offices']):return '3'
    if any(x in text for x in ['education','school','early intervention','development','employment']):return '5'
    if 'rdss' in text:return '1'
    return '2'
def render_item(item):
    links=[x for x in item.get('links',[]) if x.startswith('https://')]
    return item['org']+'\n'+item.get('what','')+'\n'+('\n'.join(links[:2]))+'\nSource checked: '+(item.get('checked') or 'Not recorded')+'. Confirm current availability and eligibility with the provider.'
def get_resource_reply(choice,page=0):
    from community_experience import enabled
    if not enabled():
        from legacy_resources import get_resource_reply as legacy_reply
        return legacy_reply(choice)
    if choice=='4':
        if enabled():
            from safety_support import information
            return information()
        return "Urgent Support\n\nIf you or someone else is in immediate danger, contact emergency services immediately. CareConnect and buddy matching are not emergency support services. Type menu for the main menu."
    if not enabled():return 'Verified support information will be available here. Type back for resource categories or menu for the main menu.'
    items=[v for v in catalogue() if group(v)==choice]
    page=max(0,min(page,max(0,(len(items)-1)//3)))
    return '\n\n'.join(render_item(v) for v in items[page*3:page*3+3])+"\n\nType 'more' for more in this category, 'back' for categories or 'menu' for the main menu."
def search(message):
    text=message.casefold()
    synonyms={'money':'financial','duit':'financial','kewangan':'financial','钱':'financial','经济':'financial','பணம்':'financial','school':'education','sekolah':'education','学校':'education','caregiving break':'respite','rehat':'respite','喘息':'respite','therapy':'therapy','kaunseling':'counselling','counseling':'counselling'}
    for term,value in synonyms.items():
        if term in text:text+=' '+value
    words=set(re.findall(r'[a-z]{3,}',text))-{'can','you','the','for','and','with','need','help','please','show','about','some','where','find','resources','resource','careconnect','could','would','how','does','want','looking','there','available','boleh','nak','tolong'}
    ranked=[]
    for item in catalogue():
        content=' '.join(str(item.get(k,'')) for k in ['org','cat','what','stage','tags']).casefold()
        score=sum(word in content for word in words)
        if score:ranked.append((score,item))
    ranked.sort(key=lambda x:-x[0])
    return '\n\n'.join(render_item(v) for _,v in ranked[:3])+"\n\nType 'back' for resource categories or 'menu' for the main menu." if ranked else get_resources_menu()
def handle(sender,text,state):
    from community_experience import enabled
    if not enabled() or not (state in {'resources_menu','resources_detail'} or state.startswith('resources_category_')):return None
    from database import update_user
    command=text.strip().casefold()
    if command in {'menu','profile','status','my status','language','ai chat','help'}:return None
    if command=='back':update_user(sender,state='resources_menu');return get_resources_menu()
    if command in {'1','2','3','4','5','6','7'}:
        update_user(sender,state='resources_category_'+command+'_0');return get_resource_reply(command)
    if command in {'more','next','previous'} and state.startswith('resources_category_'):
        _,_,category,page=state.split('_');page=max(0,int(page)+(1 if command!='previous' else -1))
        update_user(sender,state='resources_category_'+category+'_'+str(page));return get_resource_reply(category,page)
    return search(text)
