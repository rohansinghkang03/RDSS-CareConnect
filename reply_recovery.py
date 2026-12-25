"""Retry a persisted reply, never its state-changing handler. No contact URLs retained."""
import hashlib
import json
import logging
import re
import whatsapp
log=logging.getLogger(__name__)

def enabled():
    import os
    return os.getenv('REPLY_RECOVERY_ENABLED','').lower()=='true'

def _sender(value):return hashlib.sha256(value.encode()).hexdigest()
def _write(connection,sql,params=()):
    with connection:
        with connection.cursor() as cur:cur.execute(sql,params)
def _row(connection,digest):
    with connection,connection.cursor() as cur:
        cur.execute('SELECT payload,outcome,state_after,attempts FROM whatsapp_reply_recovery WHERE message_hash=%s',(digest,))
        return cur.fetchone()
def _state(sender):
    from database import get_user
    return (get_user(sender) or {}).get('state','')
def _complete(connection,digest):
    _write(connection,"UPDATE whatsapp_receipts SET status='completed',completed_at=CURRENT_TIMESTAMP WHERE message_hash=%s",(digest,))
def _clear(connection,digest):
    _write(connection,"UPDATE whatsapp_reply_recovery SET outcome='superseded',payload=NULL,updated_at=CURRENT_TIMESTAMP WHERE message_hash=%s",(digest,))

def _notice(sender):
    text="Your earlier reply could not be confirmed. We have not repeated your action. Type 'menu' to start from the main menu, 'status' to check a request, or 'my chats' for accepted connections."
    try:
        from handlers import caregiver_message
        return caregiver_message(sender,text)
    except Exception:return text

def _deliver(connection,sender,digest,send_text,initial_reply=None):
    row=_row(connection,digest)
    if not row or not row[0]:return False
    payload,outcome,state,attempts=row
    if outcome not in {'prepared','failed'} or attempts>=3:return False
    if state!=_state(sender):
        _clear(connection,digest)
        return False
    _write(connection,"UPDATE whatsapp_reply_recovery SET outcome='sending',attempts=attempts+1,updated_at=CURRENT_TIMESTAMP WHERE message_hash=%s",(digest,))
    try:
        if payload.get('request_id'):
            # Current authorisation and eligibility are checked again at the send boundary.
            from match_chat import ChatReply
            from match_chat_delivery import send
            send(sender,ChatReply(payload['text'],payload['request_id'],payload['label']))
        else:
            from delivery_text import parts
            body=str(initial_reply) if initial_reply is not None else (_notice(sender) if payload.get('private') else payload['text'])
            chunks=parts(body)
            start=0 if payload.get('private') else payload.get('parts_sent',0)
            for index in range(start,len(chunks)):
                send_text(sender,chunks[index])
                if not payload.get('private'):
                    payload['parts_sent']=index+1
                    _write(connection,"UPDATE whatsapp_reply_recovery SET payload=%s::jsonb,updated_at=CURRENT_TIMESTAMP WHERE message_hash=%s",(json.dumps(payload),digest))
    except Exception as error:
        # A provider 5xx/timeout may have accepted the message: do not automatically retry it.
        definite=isinstance(error,whatsapp.WhatsAppRejected) and isinstance(error.http_status,int) and 400<=error.http_status<500 and error.http_status not in {408,425}
        result='failed' if definite else 'unknown'
        _write(connection,"UPDATE whatsapp_reply_recovery SET outcome=%s,updated_at=CURRENT_TIMESTAMP WHERE message_hash=%s",(result,digest))
        _write(connection,"UPDATE whatsapp_receipts SET status='failed' WHERE message_hash=%s",(digest,))
        log.warning('Reply delivery incomplete; stage=outbound outcome=%s provider_http=%s provider_code=%s',result,getattr(error,'http_status',None),getattr(error,'provider_code',None))
        raise RuntimeError('Reply delivery incomplete') from None
    _write(connection,"UPDATE whatsapp_reply_recovery SET outcome='sent',payload=NULL,updated_at=CURRENT_TIMESTAMP WHERE message_hash=%s",(digest,))
    _complete(connection,digest)
    return True

def process(connection,message,digest,handler,send_text):
    sender=message['from'];sender_hash=_sender(sender)
    # Sender lock is acquired before inspecting receipts or state, including retries.
    with connection.cursor() as cur:cur.execute('SELECT pg_advisory_lock(hashtextextended(%s,301))',(sender,))
    try:
        # Minimise retention of undelivered private reply content.
        _write(connection,"UPDATE whatsapp_reply_recovery SET payload=NULL,outcome='unknown' WHERE payload IS NOT NULL AND outcome NOT IN ('sent','superseded') AND created_at<CURRENT_TIMESTAMP-INTERVAL '24 hours'")
        with connection,connection.cursor() as cur:
            cur.execute("INSERT INTO whatsapp_receipts(message_hash,status) VALUES(%s,'processing') ON CONFLICT DO NOTHING RETURNING message_hash",(digest,))
            fresh=cur.fetchone() is not None
            if not fresh:
                cur.execute('SELECT status FROM whatsapp_receipts WHERE message_hash=%s',(digest,));status=cur.fetchone()[0]
                cur.execute('SELECT sender_hash FROM whatsapp_reply_recovery WHERE message_hash=%s',(digest,));owner=cur.fetchone()
                if owner and owner[0]!=sender_hash:raise RuntimeError('Receipt sender mismatch')
        if not fresh:
            if status=='completed':return
            row=_row(connection,digest)
            if row and row[1]=='failed' and _deliver(connection,sender,digest,send_text):return
            # Acknowledge ambiguous or pre-reply failures without repeating the action.
            log.warning('Duplicate receipt withheld; no handler replay')
            return
        with connection,connection.cursor() as cur:
            cur.execute("SELECT message_hash,outcome FROM whatsapp_reply_recovery WHERE sender_hash=%s AND outcome IN ('failed','unknown','sending','prepared') AND message_hash<>%s ORDER BY created_at DESC LIMIT 1",(sender_hash,digest))
            previous=cur.fetchone()
        command=message['text']['body'].strip().casefold().rstrip(' .,!?:;。！，？：；')
        if previous and command not in {'menu','main','back','help','admin logout','logout','status','my status','resources','profile','requests','my chats','language','withdraw profile consent','withdraw consent','stop','stop chat','cancel'}:
            if previous[1]=='failed' and _deliver(connection,sender,previous[0],send_text):
                _complete(connection,digest)
                return
            _clear(connection,previous[0])
            send_text(sender,_notice(sender))
            _complete(connection,digest)
            return
        if previous:_clear(connection,previous[0])
        _write(connection,"INSERT INTO whatsapp_reply_recovery(message_hash,sender_hash,state_after,payload,outcome) VALUES(%s,%s,%s,'{}'::jsonb,'unknown')",(digest,sender_hash,_state(sender)))
        try:
            import os
            if os.getenv('REPORTING_ENABLED','').lower()=='true':
                from reporting_tracking import record_activity
                record_activity(sender,digest)
            reply=handler(sender,message['text']['body'].strip())
            from notifications import touch
            touch(sender,message.get('timestamp'),require_timestamp=True)
            from match_chat import ChatReply
            state_after=_state(sender)
            safe_screen=state_after in {'main_menu','buddy_directory','directory_detail','language_selection','basic_support','basic_time','basic_preferences'} or state_after.startswith('resources_')
            # Never retain PIN/admin, application, AI-chat or profile reply content in recovery.
            payload={'text':str(reply)} if safe_screen or isinstance(reply,ChatReply) else {'private':True}
            if isinstance(reply,ChatReply):payload.update(request_id=reply.request_id,label=reply.label)
            _write(connection,"UPDATE whatsapp_reply_recovery SET state_after=%s,payload=%s::jsonb,outcome='prepared',updated_at=CURRENT_TIMESTAMP WHERE message_hash=%s",(_state(sender),json.dumps(payload),digest))
        except Exception:
            _write(connection,"UPDATE whatsapp_receipts SET status='failed' WHERE message_hash=%s",(digest,))
            log.error('Message processing incomplete; stage=handler no handler replay')
            raise RuntimeError('Message processing incomplete') from None
        _deliver(connection,sender,digest,send_text,initial_reply=reply)
        from notifications import wake_worker
        wake_worker()
    finally:
        with connection,connection.cursor() as cur:cur.execute('SELECT pg_advisory_unlock(hashtextextended(%s,301))',(sender,))
