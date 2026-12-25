"""One contextual command list. Primary choices and private values stay intact."""
import re
import uuid
from conversation_context import current

COMMAND=r"'(?:menu|back|profile|resources|my status|status|application status|requests(?: [0-9]+)?|request [0-9]+|accept [0-9]+|decline [0-9]+|admin logout|admin login|report status|my chats|chat [0-9]+|stop chat [0-9]+|notifications(?: on| off)?|language|cancel|find a buddy|contact rdss|applications|previous suggestions|buddy profile|help)'"
LABELS={'profile':'Profile and privacy settings','resources':'Resource Hub','my status':'Request and application status','status':'Check your connection request','application status':'Check your application','requests':'Incoming connection requests','admin logout':'Sign out','admin login':'Sign in as an administrator','report status':'Check your report','my chats':'Your accepted connections','notifications':'Manage update alerts','notifications on':'Turn update alerts on','notifications off':'Stop update alerts','language':'Change language','cancel':'Cancel this step','find a buddy':'Find a Support Buddy','contact rdss':'Contact RDSS','applications':'View pending applications','previous suggestions':'Review earlier buddies in this search','buddy profile':'Your Support Buddy profile and display name'}

def organize(sender,reply,state):
    if not isinstance(reply,str):return reply
    context=current.get()
    # Literal command names are protected from translation, not from layout cleanup.
    private=[value for value in (context['protected'] if context else ()) if not re.fullmatch(COMMAND,value) and not value.isdecimal()]
    if context:context['fixed_localized']=False
    placeholders={};nonce=uuid.uuid4().hex[:12]
    for index,value in enumerate(sorted(private,key=len,reverse=True)):
        if value in reply:
            marker='__NAV_PRIVATE_'+nonce+'_'+str(index)+'__';placeholders[marker]=value;reply=reply.replace(value,marker)
    # Merge an existing section rather than appending another one.
    parts=re.split(r'(?:You can type these other commands too:|Type these commands:)',reply,maxsplit=1)
    body=parts[0];old_section=parts[1] if len(parts)>1 else ''
    discovered=re.findall(COMMAND,old_section)
    lines=[]
    primary=[]
    for raw in body.splitlines():
        line=raw.strip()
        if re.match(r'^(?:Type|Taip) ',line) and re.search(COMMAND,line):
            found=re.findall(COMMAND,line)
            if found and found[0].startswith("'stop chat "):
                lines.append(raw);continue
            if found and not (context and context.get('urgent_reply')) and found[0] not in {"'menu'","'back'","'profile'","'resources'","'my chats'","'status'","'my status'","'notifications off'","'notifications on'","'language'"}:
                primary.append(raw)
            else:discovered.extend(found)
            continue
        # Keep meaningful preceding prose, but move trailing generic reminders.
        match=re.search(r"(?:^|[.!?] )(?:Type|Taip) "+COMMAND,line)
        if match and '__NAV_PRIVATE_' not in line:
            start=match.start()+(2 if match[0].startswith(('. ', '! ', '? ')) else 0)
            discovered.extend(re.findall(COMMAND,line[start:]));raw=line[:start].rstrip()
        raw=re.sub(r"^Reply with a number[.]?(?:.*)$",'',raw)
        raw=re.sub(r"^Select a number to explore a category[.]$",'',raw)
        raw=re.sub(r"^Choose (?:a|one) number[.]?(?:.*)$",'',raw)
        raw=re.sub(r"^Pilih (?:satu )?nombor[.]?(?:.*)$",'',raw)
        lines.append(raw)
    body='\n'.join(primary+([''] if primary else [])+lines).strip()
    body=re.sub(r'\n{3,}','\n\n',body)
    if state.startswith('admin_'):
        if state=='admin_pin':commands=[('back','Cancel login'),('menu','Cancel login and return to the main menu')]
        else:
            back='Admin menu'
            if state.startswith('admin_review_'):back='Application list'
            if state.startswith('admin_note_'):back='Application review without saving this note'
            commands=[('back',back),('menu','Admin menu'),('admin logout','Sign out')]
            if state in {'admin_menu','admin_report_period'}:commands.append(('report status','Check your report'))
            if state=='admin_menu':commands.append(('notifications','Manage update alerts'))
    elif state=='language_selection':commands=[('back','Previous screen'),('menu','Show language choices')]
    else:
        back='Main menu'
        if state.startswith(('buddy_profile_','buddy_contact_')):back='Support Buddy profile' if state!='buddy_profile_menu' else 'Profile and privacy settings'
        elif state.startswith('basic_'):back='Previous profile screen'
        elif state in {'buddy_directory','directory_detail'}:back='Buddy list'
        elif state.startswith('profile_') or state=='profiling_consent':back='Previous profile screen'
        elif state.startswith('buddy_registration_') and state!='buddy_registration_submitted':back='Previous application step'
        elif state=='resources_detail' or state.startswith('resources_') and state!='resources_menu':back='Previous resource menu'
        elif state.startswith(('contact_share_','contact_chat_')):back='Your accepted connections'
        elif state.startswith('match_existing_'):back='Previously shown buddies'
        elif state=='confirm_match':back='Previously shown buddies'
        elif state=='match_seen':back='Matching options'
        elif state.startswith('match_request_'):back='Previous request step'
        elif state.startswith('buddy_request_'):back='Incoming connection requests'
        elif state in {'ai_onboarding_confirm','match_alternatives'}:back='Matching preferences'
        commands=[('back',back),('menu','Main menu')]
        if state!='main_menu':commands.append(('status','Check your connection request'))
        if state=='confirm_match' or state.startswith('match_existing_'):commands.append(('next buddy','See another Support Buddy'))
        if state in {'confirm_match','match_alternatives','match_seen'}:commands.append(('previous suggestions','Review earlier buddies in this search'))
        if state=='ai_chat':commands.extend([('resources','Resource Hub'),('profile','Profile and privacy settings')])
        if state=='main_menu':commands.append(('notifications','Manage update alerts'))
    for quoted in discovered:
        key=quoted[1:-1]
        if key in {'back','menu'}:continue
        if state=='admin_pin':continue
        # General menus need one settings command, rather than both on/off shortcuts.
        if key in {'notifications on','notifications off'} and state in {'main_menu','admin_menu'}:continue
        label=LABELS.get(key)
        if re.fullmatch(r'stop chat [0-9]+',key):label='Withdraw contact-sharing permission for this connection'
        elif re.fullmatch(r'chat [0-9]+',key):label='View this connection and chat permission'
        elif re.fullmatch(r'accept [0-9]+',key):label='Accept this connection request'
        elif re.fullmatch(r'decline [0-9]+',key):label='Decline this connection request'
        elif re.fullmatch(r'request [0-9]+',key):label='View this connection request'
        elif re.fullmatch(r'requests [0-9]+',key):label='Next page of incoming requests'
        if label and key not in {c[0] for c in commands}:commands.append((key,label))
    if context and context.get('expanded_navigation') and not state.startswith('admin_'):
        for key in ('status','my status','my chats','profile','buddy profile','resources','language','notifications'):
            if key not in {c[0] for c in commands}:commands.append((key,LABELS.get(key,key)))
    expanded=bool(context and context.get('expanded_navigation'))
    if state!='admin_pin' and not expanded:
        commands=commands[:2]+([('admin logout','Sign out')] if state.startswith('admin_') else [('help','More commands')])
    # Conversational guidance only on non-sensitive choice screens.
    if re.search(r'^\s*[1-9][.]',body,re.M):
        from community_experience import enabled as community_enabled
        first_choice=re.search(r'(?m)^[ \t]*[1-9][.]',body)
        already_guided=community_enabled() and bool(re.search(r'(?im)^(?:Choose|Select|Reply with|Tell me) ',body[:first_choice.start()]))
        sensitive=state in {'basic_review','profiling_consent','profile_review','profile_review_confirm','profile_withdraw_confirm','buddy_registration_consent','buddy_registration_cancel','confirm_match','match_request_review','buddy_profile_confirm','buddy_contact_consent'} or state.startswith(('admin_review_','contact_share_'))
        private_admin=state.startswith(('admin_pin','admin_note_','admin_verify_'))
        if not sensitive and not private_admin and not already_guided:
            invitation="Choose a number, or tell me what you need."
            if invitation not in body:body=re.sub(r'(?m)^(?=[ \t]*[1-9][.])',lambda _:invitation+'\n\n',body,count=1)
        elif community_enabled() and sensitive and not already_guided:
            body=re.sub(r'(?m)^(?=[ \t]*[1-9][.])',lambda _:"Choose one number to confirm your choice.\n\n",body,count=1)
    # Restore protected values exactly; never rewrite a caregiver's saved wording.
    for marker,value in placeholders.items():body=body.replace(marker,value)
    rows=[]
    combined_home=bool(commands and commands[0]==('back','Main menu'))
    for key,label in commands:
        if combined_home and key=='back':continue
        if key=='menu':
            rows.append(("'back', 'main', 'menu': " if combined_home else "'main', 'menu': ")+label)
        elif key=='admin logout':rows.append("'logout': "+label)
        else:rows.append("'"+key+"': "+label)
    return body+"\n\nType these commands:\n"+'\n'.join(rows)
