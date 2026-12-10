"""Authenticated admin-only removal; explicit, fresh confirmation and no bulk deletion."""
from database import get_connection,update_user,get_admin_application
from conversation_context import protect
from community_experience import enabled

def listing(sender):
    c=get_connection()
    try:rows=c.execute("SELECT id,display_name,status FROM support_buddy_applications WHERE submitted_at IS NOT NULL ORDER BY id LIMIT 100").fetchall()
    finally:c.close()
    update_user(sender,state='admin_buddies')
    lines=['Manage Support Buddies','Choose an application ID to view removal options.']
    for row in rows:protect(row['display_name']);lines.append(str(row['id'])+'. '+(row['display_name'] or 'Support Buddy')+' ('+row['status']+')')
    return '\n\n'.join(lines) if rows else "There are no submitted Support Buddy profiles to manage. Type 'back' for the admin menu."
def detail(sender,identifier):
    row=get_admin_application(identifier)
    if not row:return listing(sender)
    protect(row['display_name']);update_user(sender,state='admin_buddy_manage_'+str(identifier))
    return 'Support Buddy: '+(row['display_name'] or 'Support Buddy')+'\nStatus: '+row['status']+"\nVerification phone: +"+row['sender']+"\n\n1. Remove Support Buddy profile\n2. Return to buddy list"
def prepare(sender,identifier):
    c=get_connection()
    try:
        with c:
            row=c.execute('SELECT id,display_name,review_version FROM support_buddy_applications WHERE id=? FOR SHARE',(identifier,)).fetchone()
            if not row:return listing(sender)
            c.execute('INSERT INTO admin_buddy_removal_drafts(sender,application_id,review_version) VALUES(?,?,?) ON CONFLICT(sender) DO UPDATE SET application_id=EXCLUDED.application_id,review_version=EXCLUDED.review_version,created_at=CURRENT_TIMESTAMP',(sender,identifier,row['review_version']))
    finally:c.close()
    protect(row['display_name']);update_user(sender,state='admin_buddy_remove_'+str(identifier))
    return 'Remove '+(row['display_name'] or 'this Support Buddy')+'?\n\nThis deletes their buddy application/profile and closes all associated pending and accepted connections. Future chat links will stop. Their ordinary caregiver account remains. Numbers or links already shared cannot be recalled. This cannot be undone in the bot.\n\n1. Confirm removal\n2. Cancel'
def remove(sender,identifier):
    c=get_connection()
    try:
        with c:
            app=c.execute('SELECT * FROM support_buddy_applications WHERE id=? FOR UPDATE',(identifier,)).fetchone()
            draft=c.execute("SELECT * FROM admin_buddy_removal_drafts WHERE sender=? AND application_id=? AND created_at>CURRENT_TIMESTAMP-INTERVAL '10 minutes' FOR UPDATE",(sender,identifier)).fetchone()
            if not app or not draft or app['review_version']!=draft['review_version']:raise PermissionError('Removal review expired or the application changed. Open it again.')
            requests=c.execute('SELECT id,requester,buddy_sender FROM match_requests WHERE buddy_id=? FOR UPDATE',(identifier,)).fetchall()
            ids=[r['id'] for r in requests]
            # Delete explicit dependencies, including legacy rows without cascading foreign keys.
            for table,column in [('caregiver_sharing_decisions','match_request_id'),('match_chat_deliveries','request_id'),('match_chat_permissions','request_id'),('match_chat_prompts','request_id'),('connection_request_details','request_id'),('connection_accept_notices','request_id')]:
                if c.execute('SELECT to_regclass(?)',(table,)).fetchone()[0] is not None:c.execute('DELETE FROM '+table+' WHERE '+column+'=ANY(?)',(ids,))
            if c.execute("SELECT to_regclass('notification_outbox')").fetchone()[0] is not None:
                c.execute('DELETE FROM notification_outbox WHERE (event IN (\'connection_request\',\'connection_accepted\',\'connection_declined\',\'chat_ready\') AND entity_id=ANY(?)) OR (event IN (\'application_submitted\',\'application_approved\',\'application_rejected\',\'application_verified\') AND entity_id=?)',(ids,identifier))
            c.execute('DELETE FROM match_previews WHERE buddy_id=?',(identifier,))
            c.execute('DELETE FROM connection_request_drafts WHERE buddy_id=?',(identifier,))
            c.execute('DELETE FROM match_requests WHERE buddy_id=?',(identifier,))
            c.execute('DELETE FROM admin_review_events WHERE application_id=?',(identifier,))
            c.execute('DELETE FROM buddy_profile_edit_drafts WHERE application_id=?',(identifier,))
            c.execute('DELETE FROM buddy_profile_edits WHERE application_id=?',(identifier,))
            c.execute('DELETE FROM buddy_whatsapp_consent WHERE application_id=?',(identifier,))
            c.execute('DELETE FROM admin_verification_drafts WHERE application_id=?',(identifier,))
            c.execute('DELETE FROM support_buddy_drafts WHERE sender=?',(app['sender'],))
            c.execute('DELETE FROM support_buddy_applications WHERE id=?',(identifier,))
            c.execute('DELETE FROM buddy_list_sessions')
            c.execute('INSERT INTO admin_buddy_removals(former_application_id,actor,affected_connections) VALUES(?,?,?)',(identifier,sender,len(ids)))
            return len(ids)
    finally:c.close()
def handle(sender,text,state):
    if not enabled() or not state.startswith(('admin_buddies','admin_buddy_manage_','admin_buddy_remove_')):return None
    command=text.strip().casefold()
    if command in {'back','cancel'}:
        if state=='admin_buddies':
            from handlers import admin_menu_reply
            update_user(sender,state='admin_menu')
            return admin_menu_reply()
        return listing(sender)
    if state=='admin_buddies':return detail(sender,int(command)) if command.isdigit() else listing(sender)
    identifier=int(state.rsplit('_',1)[1])
    if state.startswith('admin_buddy_manage_'):
        if command=='1':return prepare(sender,identifier)
        if command=='2':return listing(sender)
        return detail(sender,identifier)
    if command=='2':return detail(sender,identifier)
    if command!='1':return 'Reply 1 to confirm removal or 2 to cancel. Nothing has been removed.'
    try:count=remove(sender,identifier)
    except PermissionError as error:return str(error)
    update_user(sender,state='admin_menu')
    return 'Support Buddy profile removed. '+str(count)+" associated connections were closed. Type 'back' for the admin menu."
