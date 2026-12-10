"""One optional response per person/connection after an accepted contact-link send."""
from database import get_connection,update_user
from community_experience import enabled
VERSION='careconnect-connection-feedback-v1'
def prompt(sender,request_id):
    if not enabled():return ''
    c=get_connection()
    try:
        row=c.execute("SELECT requester,buddy_sender FROM match_requests WHERE id=? AND status='accepted' AND (requester=? OR buddy_sender=?)",(request_id,sender,sender)).fetchone()
        old=c.execute('SELECT feedback FROM connection_feedback WHERE sender=? AND request_id=?',(sender,request_id)).fetchone()
        if not row or (old and old['feedback']):return ''
        role='finding a buddy' if row['requester']==sender else 'receiving and accepting this request'
        from handlers import caregiver_message
        return '\n\n'+caregiver_message(sender,"How was "+role+"? Type 'feedback' to share a quick comment with RDSS (optional).",required_text="'feedback'")
    finally:c.close()
def delivered(sender,request_id):
    if not enabled():return
    c=get_connection()
    try:
        with c:
            row=c.execute("SELECT requester,buddy_sender,created_at FROM match_requests WHERE id=? AND status='accepted' AND (requester=? OR buddy_sender=?) FOR SHARE",(request_id,sender,sender)).fetchone()
            sent=c.execute("SELECT 1 FROM match_chat_deliveries WHERE request_id=? AND sender=? AND outcome='accepted' LIMIT 1",(request_id,sender)).fetchone()
            if not row or not sent:return
            ref='CC-'+str(request_id)
            c.execute('INSERT INTO connection_feedback(request_id,connection_ref,sender,role,prompt_version) VALUES(?,?,?,?,?) ON CONFLICT(sender,connection_ref) DO NOTHING',(request_id,ref,sender,'caregiver' if sender==row['requester'] else 'support_buddy',VERSION))
    finally:c.close()
def handle(sender,text,state):
    if not enabled():return None
    command=text.strip().casefold()
    if command not in {'feedback','give feedback','leave feedback'} and state!='connection_feedback_text':return None
    if command in {'menu','back','cancel','skip','profile','status','my status','language','resources'}:
        if command in {'cancel','skip','back'}:update_user(sender,state='main_menu');return 'Feedback skipped. Nothing was submitted. Type menu to return.'
        return None
    c=get_connection()
    try:
        row=c.execute('SELECT id,request_id,role FROM connection_feedback WHERE sender=? AND submitted_at IS NULL ORDER BY invited_at DESC,id DESC LIMIT 1',(sender,)).fetchone()
        if not row:return "There is no feedback invitation waiting. Feedback opens after your WhatsApp chat link is sent. Type 'menu' to return."
        if state!='connection_feedback_text' or command in {'feedback','give feedback','leave feedback'}:
            update_user(sender,state='connection_feedback_text')
            return "How was your CareConnect connection experience? Send one short comment to share with RDSS and include in administrator reports. Leave out sensitive details. Type 'skip' to decline or 'menu' to leave."
        value=text.strip()
        if not 1<=len(value)<=1000:return "Please keep your feedback to 1,000 characters or fewer. Type 'skip' to decline."
        with c:
            c.execute('UPDATE connection_feedback SET feedback=?,submitted_at=CURRENT_TIMESTAMP WHERE id=? AND sender=? AND submitted_at IS NULL',(value,row['id'],sender))
        update_user(sender,state='main_menu')
        return "Thank you. Your feedback has been saved for RDSS. 💜 Type 'menu' to return."
    finally:c.close()
