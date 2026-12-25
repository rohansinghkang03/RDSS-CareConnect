"""Signed WhatsApp webhook. Importing this module never changes the database."""
import hashlib
import hmac
import logging
import os
from flask import Flask, request
from handlers import handle_message
from whatsapp import send_message
from database_postgres import get_connection

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024
logger = logging.getLogger(__name__)


@app.get('/webhook')
def verify_webhook():
    expected = os.getenv('VERIFY_TOKEN', '')
    provided = request.args.get('hub.verify_token', '')
    if (expected and request.args.get('hub.mode') == 'subscribe'
            and hmac.compare_digest(provided, expected)):
        return request.args.get('hub.challenge', ''), 200
    return 'Verification failed', 403


def process_message(message):
    if not isinstance(message, dict) or message.get('type') != 'text':
        return
    sender, identifier = message.get('from'), message.get('id')
    body = message.get('text', {}).get('body') if isinstance(message.get('text'), dict) else None
    if not all(isinstance(v, str) and v for v in (sender, identifier, body)):
        return
    digest = hashlib.sha256(identifier.encode()).hexdigest()
    connection = get_connection()
    try:
        from reply_recovery import enabled as recovery_enabled
        if recovery_enabled():
            from reply_recovery import process
            return process(connection,message,digest,handle_message,send_message)
        with connection:
            with connection.cursor() as cursor:
                cursor.execute("INSERT INTO whatsapp_receipts(message_hash,status) VALUES (%s,'processing') ON CONFLICT DO NOTHING RETURNING message_hash", (digest,))
                if cursor.fetchone() is None:
                    cursor.execute('SELECT status FROM whatsapp_receipts WHERE message_hash=%s', (digest,))
                    if cursor.fetchone()[0] == 'completed':
                        return
                    raise RuntimeError('Receipt requires reconciliation')
        # Serialize messages for a sender across workers without storing their number.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(hashtextextended(%s, 301))", (sender,))
        try:
            if os.getenv('REPORTING_ENABLED','').lower()=='true':
                from reporting_tracking import record_activity
                record_activity(sender,digest)
            from notifications import touch
            reply = handle_message(sender, body.strip())
            touch(sender,message.get('timestamp'),require_timestamp=True)
            from match_chat import ChatReply
            if isinstance(reply,ChatReply):
                from match_chat_delivery import send as send_match_chat
                send_match_chat(sender,reply)
            else:send_message(sender, reply)
        except Exception:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute("UPDATE whatsapp_receipts SET status='failed' WHERE message_hash=%s", (digest,))
            logger.error('WhatsApp processing failed; receipt requires reconciliation')
            raise RuntimeError('Message processing failed') from None
        else:
            from notifications import wake_worker as wake_notifications
            wake_notifications()
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute("UPDATE whatsapp_receipts SET status='completed', completed_at=CURRENT_TIMESTAMP WHERE message_hash=%s", (digest,))
        finally:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_unlock(hashtextextended(%s, 301))", (sender,))
    finally:
        connection.close()


@app.post('/webhook')
def receive_message():
    secret = os.getenv('WHATSAPP_APP_SECRET', '')
    signature = request.headers.get('X-Hub-Signature-256', '')
    expected = 'sha256=' + hmac.new(secret.encode(), request.get_data(), hashlib.sha256).hexdigest()
    if not secret or not hmac.compare_digest(signature, expected):
        return 'Invalid signature', 403
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return 'Invalid payload', 400
    try:
        for entry in data.get('entry', []):
            for change in entry.get('changes', []):
                value = change.get('value', {})
                if not isinstance(value, dict):
                    return 'Invalid payload', 400
                if os.getenv('REPORTING_ENABLED','').lower()=='true':
                    from reporting_tracking import record_status
                    for status in value.get('statuses',[]):
                        record_status(status)
                for message in value.get('messages', []):
                    process_message(message)
    except (AttributeError, TypeError):
        return 'Invalid payload', 400
    except Exception:
        logger.error('Webhook failed; inspect receipt status')
        return 'Processing failed', 503
    return 'EVENT_RECEIVED', 200


@app.before_request
def resume_reports():
    # Lazy start avoids database access or threads during module import/preload.
    from reporting_jobs import wake_worker
    wake_worker()
    from retention import wake_cleanup
    wake_cleanup()
    from notifications import wake_worker as wake_notifications
    wake_notifications()


@app.get('/')
def home():
    return 'RDSS CareConnect is running!', 200


@app.get('/health')
def health():
    from reply_recovery import enabled as recovery_enabled
    if recovery_enabled():
        recovery_connection=None
        try:
            recovery_connection=get_connection()
            with recovery_connection,recovery_connection.cursor() as cur:
                cur.execute("SELECT to_regclass('whatsapp_reply_recovery') IS NOT NULL")
                if not cur.fetchone()[0]:return {'status':'unavailable','reply_recovery':'unavailable'},503
        except Exception:return {'status':'unavailable','reply_recovery':'unavailable'},503
        finally:
            if recovery_connection:recovery_connection.close()
    if os.getenv('REPORTING_ENABLED','').lower()!='true':
        return {'status':'ok','reporting':'disabled'},200
    from pathlib import Path
    connection=None
    try:
        connection=get_connection()
        with connection:
            with connection.cursor() as cur:
                cur.execute("SELECT 1 FROM reporting_settings WHERE key='phase3_v1'")
                ready=cur.fetchone() is not None
                cur.execute("SELECT to_regclass('communication_preferences') IS NOT NULL")
                conversation_ready=cur.fetchone()[0]
                from match_chat_store import enabled
                chat_enabled=enabled()
                cur.execute("SELECT to_regclass('match_chat_permissions') IS NOT NULL AND to_regclass('match_chat_deliveries') IS NOT NULL")
                chat_ready=cur.fetchone()[0] if chat_enabled else True
                from notifications import enabled as notifications_enabled
                alerts_enabled=notifications_enabled()
                cur.execute("SELECT to_regclass('notification_preferences') IS NOT NULL AND to_regclass('notification_outbox') IS NOT NULL")
                alerts_ready=cur.fetchone()[0] if alerts_enabled else True
                from connection_requests import enabled as connection_updates_enabled
                connection_updates=connection_updates_enabled()
                cur.execute("SELECT to_regclass('connection_request_drafts') IS NOT NULL AND to_regclass('connection_request_details') IS NOT NULL AND to_regclass('connection_accept_notices') IS NOT NULL AND to_regclass('buddy_profile_edit_drafts') IS NOT NULL AND to_regclass('buddy_profile_edits') IS NOT NULL AND to_regclass('buddy_whatsapp_consent') IS NOT NULL AND to_regclass('admin_verification_drafts') IS NOT NULL AND EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema=current_schema() AND table_name='support_buddy_applications' AND column_name='verified_by_name')")
                connection_updates_ready=cur.fetchone()[0] if connection_updates else True
                basic_enabled=os.getenv('BASIC_PROFILE_ENABLED','').lower()=='true'
                cur.execute("SELECT to_regclass('basic_profiles') IS NOT NULL AND to_regclass('basic_profile_drafts') IS NOT NULL AND to_regclass('buddy_list_sessions') IS NOT NULL AND to_regclass('admin_login_prompts') IS NOT NULL")
                basic_ready=(cur.fetchone()[0] and connection_updates) if basic_enabled else True
                community_enabled=os.getenv('COMMUNITY_EXPERIENCE_ENABLED','').lower()=='true'
                cur.execute("SELECT to_regclass('connection_feedback') IS NOT NULL AND to_regclass('admin_buddy_removal_drafts') IS NOT NULL AND to_regclass('admin_buddy_removals') IS NOT NULL")
                community_ready=(cur.fetchone()[0] and basic_enabled and connection_updates) if community_enabled else True
        ready=ready and community_ready
        ready=ready and basic_ready
        ready=ready and (Path(__file__).parent/'report_templates'/'CareConnectStatistics_Template.xlsx').is_file()
        if community_enabled:
            ready=ready and (Path(__file__).parent/'report_templates'/'CareConnectStatistics_Community.xlsx').is_file()
        return {'status':'ok' if ready and conversation_ready and chat_ready and alerts_ready and connection_updates_ready else 'unavailable',
                'reporting':'ready' if ready else 'unavailable',
                'conversation':'ready' if conversation_ready else 'unavailable',
                'match_chat':('ready' if chat_ready else 'unavailable') if chat_enabled else 'disabled',
                'notifications':('ready' if alerts_ready else 'unavailable') if alerts_enabled else 'disabled',
                'connection_updates':('ready' if connection_updates_ready else 'unavailable') if connection_updates else 'disabled'},200 if ready and conversation_ready and chat_ready and alerts_ready and connection_updates_ready else 503
    except Exception:
        return {'status':'unavailable','reporting':'unavailable'},503
    finally:
        if connection:connection.close()


if __name__ == '__main__':
    app.run(port=8000, debug=False)
