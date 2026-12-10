"""Conversational hub, resources, post-delivery feedback and admin removal. Isolated data only."""
import os,unittest,datetime
from unittest.mock import patch
import test_phase2 as base
import test_phase5_match_chat as p5
import test_phase10_basic_profile as p10
import test_phase11_release_stress as p11
import test_phase4 as p4
import community_experience as community
import connection_feedback as feedback
import connection_requests as cr
import admin_buddies
import match_chat_store as store
import reporting_data as reports
import reporting_workbook as excel

class CommunityTests(unittest.TestCase):
    rows=p10.BasicProfileTests.rows
    profile=p10.BasicProfileTests.profile
    setUpClass=classmethod(base.Phase2Tests.setUpClass.__func__)
    tearDownClass=classmethod(base.Phase2Tests.tearDownClass.__func__)
    migrate=staticmethod(base.Phase2Tests.migrate)
    prepare_request=p11.ReleaseStressTests.prepare_request
    def setUp(self):
        p10.BasicProfileTests.setUp(self)
        self.rows((base.ROOT/'community_schema.sql').read_text())
        self.rows('TRUNCATE admin_buddy_removals')
        flag=patch.dict(os.environ,{'COMMUNITY_EXPERIENCE_ENABLED':'true'});flag.start();self.addCleanup(flag.stop)
    def accepted(self):
        self.prepare_request();base.database.create_selected_match_request(p5.CARE)
        rid=self.rows('SELECT id FROM match_requests')[0][0]
        cr.show_accept_notice(p5.BUD,rid);base.database.respond_to_buddy_request(p5.BUD,rid,'accepted')
        return rid
    def delivered(self,sender,rid):
        identifier,url=store.authorize_delivery(sender,rid)
        store.record_delivery(identifier,'accepted','synthetic-provider')
        feedback.delivered(sender,rid)
    def test_hub_menu_reordered_and_talking_does_not_leave_pending_request(self):
        reply=base.handlers.handle_message(p5.CARE,'menu')
        self.assertIn('2. 📚 Explore resources',reply);self.assertIn('8. 💬 Just talk with CareConnect',reply)
        self.assertNotIn('Talk to CareConnect AI',reply)
        reply=base.handlers.handle_message(p5.CARE,'2');self.assertIn('Resource Hub',reply)
        base.database.update_user(p5.CARE,state='main_menu')
        self.classifier.return_value=p4.decision('none')
        base.chat.ask_careconnect.return_value='A synthetic supportive reply.'
        reply=base.handlers.handle_message(p5.CARE,'I feel tired and would like to talk')
        self.assertIn('supportive reply',reply)
        base.database.update_user(p5.CARE,state='match_pending')
        reply=base.handlers.handle_message(p5.CARE,'Can I talk while I wait?')
        self.assertIn('supportive reply',reply);self.assertEqual(base.database.get_user(p5.CARE)['state'],'match_pending')
    def test_application_skips_membership_and_admin_only_sees_registered_phone(self):
        base.database.update_user(p5.CARE,state='main_menu')
        reply=base.handlers.handle_message(p5.CARE,'3');self.assertIn('full name',reply.lower())
        reply=base.handlers.handle_message(p5.CARE,'Synthetic Real Name')
        self.assertIn('caregiver',reply.lower());self.assertNotIn('RDSS community',reply)
        for answer in ['3','1,2','3','1','I enjoy listening.']:
            reply=base.handlers.handle_message(p5.CARE,answer)
        self.assertIn('Continue to consent',reply);self.assertNotIn('RDSS member:',reply)
        base.handlers.handle_message(p5.CARE,'1');base.handlers.handle_message(p5.CARE,'1')
        app=base.database.get_support_buddy_application(p5.CARE)
        self.assertEqual(app['verification_required'],1)
        private=base.handlers.admin_application_detail(app['id'])
        self.assertIn('Verification phone: +'+p5.CARE,private)
        self.assertNotIn('RDSS member:',private)
        listing=base.handlers.find_matches(base.database.get_user(p5.BUD))
        self.assertNotIn(p5.CARE,str(listing))
    def test_multiselect_instruction_is_above_choices(self):
        for step in ['support_types','availability','contact_methods']:
            prompt=base.handlers.registration_prompt(step)
            self.assertLess(prompt.index('Choose one or more'),prompt.index('1.'))
        import basic_profile
        prompt=basic_profile.screen(p5.CARE,'basic_languages')
        self.assertLess(prompt.index('Choose one or more'),prompt.index('1.'))
    def test_safety_overrides_private_form_without_saving_or_dispatch_promise(self):
        import basic_profile
        basic_profile.begin(p5.CARE)
        before=basic_profile.draft(p5.CARE)['display_name']
        for message in ['I want to kill myself','aku taknak hidup dah','我不想活了','எனக்கு தற்கொலை எண்ணம் வருகிறது']:
            reply=base.handlers.handle_message(p5.CARE,message)
            self.assertIn('1771',reply);self.assertIn('995',reply)
            self.assertNotIn('report has been sent',reply)
            self.assertEqual(basic_profile.draft(p5.CARE)['display_name'],before)
            self.assertEqual(base.database.get_user(p5.CARE)['state'],'basic_name')
        from safety_support import relevant
        self.assertFalse(relevant('I am tired after caregiving all day'))
    def test_catalogue_search_uses_supplied_links_and_more_pages(self):
        import resources
        self.assertEqual(len(resources.catalogue()),79)
        result=resources.search('I need financial support')
        self.assertIn('https://',result);self.assertIn('Source checked:',result)
        base.database.update_user(p5.CARE,state='resources_menu')
        result=base.handlers.handle_message(p5.CARE,'6');self.assertIn('respite',result.lower())
        first=result;result=base.handlers.handle_message(p5.CARE,'more')
        self.assertNotEqual(first,result)
    def test_natural_other_buddies_action_leaves_detail_without_sending(self):
        import buddy_directory
        buddy_directory.show(p5.CARE,fresh=True);buddy_directory.select(p5.CARE,1)
        self.classifier.return_value=p4.decision('next_match')
        reply=base.handlers.handle_message(p5.CARE,'show me the other buddies instead')
        self.assertIn('People you could connect with',reply)
        self.assertEqual(self.rows('SELECT * FROM match_requests'),[])
    def test_feedback_only_opens_after_confirmed_contact_link_send_and_is_role_bound(self):
        rid=self.accepted()
        self.assertIn('no feedback invitation',base.handlers.handle_message(p5.CARE,'feedback'))
        self.assertEqual(self.rows('SELECT * FROM connection_feedback'),[])
        self.delivered(p5.CARE,rid);self.delivered(p5.BUD,rid);self.delivered(p5.BUD,rid)
        self.assertEqual(self.rows('SELECT count(*) FROM connection_feedback')[0][0],2)
        for sender,comment in [(p5.CARE,'Finding someone was straightforward.'),(p5.BUD,'The request was clear.')]:
            base.handlers.handle_message(sender,'feedback');reply=base.handlers.handle_message(sender,comment)
            self.assertIn('saved for RDSS',reply)
        rows=self.rows('SELECT role,feedback FROM connection_feedback ORDER BY role')
        self.assertEqual(rows,[('caregiver','Finding someone was straightforward.'),('support_buddy','The request was clear.')])
        self.assertIn('no feedback invitation',base.handlers.handle_message(p5.OUT,'feedback'))
    def test_all_retained_feedback_is_not_filtered_by_statistics_period(self):
        rid=self.accepted();self.delivered(p5.CARE,rid)
        self.rows("UPDATE connection_feedback SET feedback='Older feedback',submitted_at=CURRENT_TIMESTAMP-INTERVAL '60 days'")
        today=datetime.datetime.now(reports.SGT).date()
        a=reports.snapshot(today-datetime.timedelta(days=6),today)
        b=reports.snapshot(today-datetime.timedelta(days=29),today)
        self.assertEqual(a['feedback'],b['feedback']);self.assertEqual(a['feedback'][0][-1],'Older feedback')
    def test_admin_removal_needs_explicit_fresh_choice_and_preserves_basic_account(self):
        rid=self.accepted();self.delivered(p5.CARE,rid)
        admin_buddies.prepare(p5.OUT,self.buddy)
        self.rows('UPDATE support_buddy_applications SET review_version=review_version+1 WHERE id=%s',(self.buddy,))
        with self.assertRaises(PermissionError):admin_buddies.remove(p5.OUT,self.buddy)
        before=self.rows('SELECT display_name,chat_languages FROM basic_profiles WHERE sender=%s',(p5.BUD,))
        admin_buddies.prepare(p5.OUT,self.buddy)
        count=admin_buddies.remove(p5.OUT,self.buddy)
        self.assertEqual(count,1);self.assertIsNone(base.database.get_support_buddy_application(p5.BUD))
        self.assertEqual(before,self.rows('SELECT display_name,chat_languages FROM basic_profiles WHERE sender=%s',(p5.BUD,)))
        self.assertEqual(self.rows('SELECT * FROM match_requests'),[])
        self.assertEqual(self.rows('SELECT * FROM match_chat_permissions'),[])
        with self.assertRaises(PermissionError):store.authorize_delivery(p5.CARE,rid)
    def test_removal_cannot_be_invoked_without_current_admin_login(self):
        base.database.update_user(p5.OUT,state='admin_buddy_remove_'+str(self.buddy))
        with patch.object(base.handlers,'ADMIN_PHONE_NUMBERS',frozenset({p5.OUT})),patch.object(base.handlers,'ADMIN_PIN','Synthetic-PIN'):
            reply=base.handlers.handle_message(p5.OUT,'1')
        self.assertIn('expired',reply);self.assertIsNotNone(base.database.get_support_buddy_application(p5.BUD))

    def test_authenticated_admin_can_review_cancel_and_remove_with_queued_alerts(self):
        import reporting_auth
        self.rows((base.ROOT/'notifications_schema.sql').read_text())
        rid=self.accepted()
        self.rows("INSERT INTO notification_outbox(recipient,event,entity_id,event_key) VALUES(%s,'connection_accepted',%s,'synthetic')",(p5.CARE,rid))
        base.database.update_user(p5.OUT,state='admin_menu')
        with patch.object(base.handlers,'ADMIN_PHONE_NUMBERS',frozenset({p5.OUT})),patch.object(base.handlers,'ADMIN_PIN','Synthetic-PIN'),patch.object(reporting_auth,'session_valid',return_value=True):
            self.assertIn('Manage Support Buddies',base.handlers.handle_message(p5.OUT,'5'))
            self.assertIn('Admin Panel',base.handlers.handle_message(p5.OUT,'back'))
            base.handlers.handle_message(p5.OUT,'5')
            base.handlers.handle_message(p5.OUT,str(self.buddy))
            self.assertIn('Confirm removal',base.handlers.handle_message(p5.OUT,'1'))
            self.assertIn('Nothing has been removed',base.handlers.handle_message(p5.OUT,'yes'))
            base.handlers.handle_message(p5.OUT,'2')
            self.assertIsNotNone(base.database.get_support_buddy_application(p5.BUD))
            base.handlers.handle_message(p5.OUT,'1');reply=base.handlers.handle_message(p5.OUT,'1')
        self.assertIn('profile removed',reply)
        self.assertEqual(self.rows('SELECT * FROM notification_outbox'),[])
        self.assertEqual(self.rows('SELECT count(*) FROM admin_buddy_removals')[0][0],1)

    def test_feedback_prompt_is_attached_to_link_not_earlier_explanation(self):
        rid=self.accepted()
        from match_chat import ChatReply
        import match_chat_delivery as delivery
        import whatsapp
        reply=ChatReply('A long explanation. '*80,rid,'Chat with your match')
        with patch.object(whatsapp,'send_message',return_value='synthetic-text') as text,patch.object(whatsapp,'send_chat_url_button',return_value='synthetic-button') as button:
            delivery.send(p5.CARE,reply)
        self.assertNotIn("Type 'feedback'",text.call_args[0][1])
        self.assertIn("Type 'feedback'",button.call_args[0][1])
        self.assertEqual(self.rows('SELECT count(*) FROM connection_feedback')[0][0],1)
    def test_report_feedback_expands_and_user_text_is_not_formula(self):
        import tempfile,zipfile
        from xml.etree import ElementTree as E
        today=datetime.datetime.now(reports.SGT).date()
        data=reports.snapshot(today-datetime.timedelta(days=6),today)
        data['feedback']=[(i,'CC-'+str(i),'caregiver','synthetic-report-id',datetime.datetime.now(reports.SGT),'=HYPERLINK("https://invalid.example")') for i in range(1,251)]
        with tempfile.TemporaryDirectory() as temp:
            path=__import__('pathlib').Path(temp)/'report.xlsx';excel.build_report(data,path)
            book=excel.Book(path)
            self.assertEqual(book.value('Connection feedback','B256'),250)
            self.assertEqual(book.value('Connection feedback','D7'),'Caregiver')
            cell=book.cells['Connection feedback','G7']
            self.assertEqual(cell.get('t'),'inlineStr');self.assertIsNone(cell.find(excel.tag('f')))
            self.assertIsInstance(book.value('Connection feedback','F7'),(float,int))
            with zipfile.ZipFile(path) as z:
                tables=[E.fromstring(z.read(name)) for name in z.namelist() if name.startswith('xl/tables/') and name.endswith('.xml')]
                table=next(t for t in tables if t.get('displayName')=='ConnectionFeedbackTable')
                self.assertEqual(table.get('ref'),'B6:G256')
