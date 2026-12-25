"""Beta feedback regressions and cross-language fault matrix. Disposable PostgreSQL only."""
import concurrent.futures
import hashlib
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch
import test_phase2 as base
import test_phase5_match_chat as p5
import test_phase12_community as p12
import resources
import reply_recovery
import whatsapp

class BetaPatchTests(unittest.TestCase):
    rows=p12.CommunityTests.rows
    profile=p12.CommunityTests.profile
    prepare_request=p12.CommunityTests.prepare_request
    setUpClass=classmethod(base.Phase2Tests.setUpClass.__func__)
    tearDownClass=classmethod(base.Phase2Tests.tearDownClass.__func__)
    migrate=staticmethod(base.Phase2Tests.migrate)
    def setUp(self):
        p12.CommunityTests.setUp(self)
        self.rows((base.ROOT/'reply_recovery_schema.sql').read_text())
        flag=patch.dict(os.environ,{'REPLY_RECOVERY_ENABLED':'true'});flag.start();self.addCleanup(flag.stop)
        self.message={'from':p5.CARE,'id':'synthetic-webhook-1','type':'text','text':{'body':'2'},'timestamp':'1798110900'}
    def process(self,message=None):
        base.web.process_message(message or self.message)
    def test_every_catalogue_record_and_url_is_reachable(self):
        items=resources.catalogue();seen=[]
        for key in resources.CATEGORIES:
            if key=='4':continue
            category=[x for x in items if resources.group(x)==key]
            for page in range(len(resources.pages(category))):
                body=resources.listing(category,page)
                self.assertLess(len(body),3500)
                self.assertNotIn('Confirm current',body)
                for item in resources.pages(category)[page]:
                    seen.append(item)
                    for link in item['links']:self.assertIn(link,body)
        self.assertCountEqual(seen,items)
        for item in items:
            detail=resources.render_item(item,True)
            for url in item['links']:self.assertIn(url,detail)
    def test_rdss_financial_and_emotional_paths_have_back_and_all_links(self):
        base.database.update_user(p5.CARE,state='resources_menu')
        self.assertIn('Financial schemes',base.handlers.handle_message(p5.CARE,'1'))
        first=base.handlers.handle_message(p5.CARE,'1');self.assertIn('Medical Intervention',first)
        self.assertNotIn('$6',first)
        for page in range(len(resources.pages(resources.schemes()))):
            body=resources.financial(page)
            for item in resources.pages(resources.schemes())[page]:
                for url in item['links']:self.assertIn(url,body)
        base.handlers.handle_message(p5.CARE,'back');self.assertEqual(base.database.get_user(p5.CARE)['state'],'resources_rdss_menu')
        self.assertIn('Siblings',base.handlers.handle_message(p5.CARE,'2'))
        self.assertIn('Marriage counselling',base.handlers.handle_message(p5.CARE,'3'))
        self.assertEqual(base.database.get_user(p5.CARE)['state'].split('_')[:2],['resources','results'])
        self.assertIn('Resource Hub',base.handlers.handle_message(p5.CARE,'back'))
    def test_resource_search_pages_and_language_synonyms(self):
        for message in ['financial','bantuan kewangan','经济援助','經濟援助','நிதி','respite','rehat','equipment','peralatan','设备']:
            with self.subTest(message=message):
                first=resources.start_search(p5.CARE,message)
                self.assertNotIn('No matching entries',first)
                state=base.database.get_user(p5.CARE)['state'];self.assertNotIn(message,state)
                items=resources.state_items(state);self.assertGreater(len(items),0)
                outputs=[first]
                for _ in range(len(resources.pages(items))-1):outputs.append(base.handlers.handle_message(p5.CARE,'more'))
                for item in items:self.assertTrue(any(item['org'] in body for body in outputs))
                last=base.handlers.handle_message(p5.CARE,'more');self.assertEqual(base.database.get_user(p5.CARE)['state'].rsplit('_',1)[1],str(len(resources.pages(items))-1))
                base.handlers.handle_message(p5.CARE,'previous')
    def test_unsafe_url_schemes_rejected_without_dropping_supplied_http(self):
        for value in ['javascript:alert(1)','https://user:pass@example.com','https://example.com\nsecret','file:///etc/passwd']:
            self.assertFalse(resources.safe_link(value))
        for value in ['http://haemophilia.org.sg','https://rdss.org.sg/']:self.assertTrue(resources.safe_link(value))
    def test_definite_send_failure_retries_reply_without_repeating_handler(self):
        for language in ['English','Malay','Mandarin Chinese','Tamil']:
            with self.subTest(language=language):
                base.database.set_language_preference(p5.CARE,language)
                message=dict(self.message,id='synthetic-'+language)
                def advance(sender,body):base.database.update_user(sender,state='directory_detail');return 'Synthetic Buddy\n1. Prepare a connection request\n2. Return to list'
                with patch.object(base.web,'handle_message',side_effect=advance) as handler,patch.object(base.web,'send_message',side_effect=[whatsapp.WhatsAppRejected(401,190),'synthetic-provider']) as send:
                    with self.assertRaises(RuntimeError):self.process(message)
                    self.process(message);self.assertEqual(handler.call_count,1);self.assertEqual(send.call_count,2)
                    self.assertEqual(send.call_args_list[0],send.call_args_list[1])
                    self.process(message);self.assertEqual(send.call_count,2)
                self.assertEqual(self.rows('SELECT payload FROM whatsapp_reply_recovery WHERE message_hash=%s',(hashlib.sha256(message['id'].encode()).hexdigest(),))[0][0],None)
    def test_new_numeric_input_recovers_failed_screen_without_treating_it_as_new_choice(self):
        with patch.object(base.web,'handle_message',return_value='A saved detail screen') as handler,patch.object(base.web,'send_message',side_effect=[whatsapp.WhatsAppRejected(400,100),'synthetic-provider']) as send:
            with self.assertRaises(RuntimeError):self.process()
            self.process(dict(self.message,id='synthetic-next'))
            self.assertEqual(handler.call_count,1);self.assertEqual(send.call_args[0][1],'A saved detail screen')
    def test_ambiguous_send_never_resends_or_reruns_action(self):
        for error in [RuntimeError('timeout'),whatsapp.WhatsAppRejected(503,2),whatsapp.WhatsAppRejected(408,None)]:
            with self.subTest(error=type(error).__name__):
                self.rows('TRUNCATE whatsapp_receipts CASCADE')
                with patch.object(base.web,'handle_message',return_value='A saved screen') as handler,patch.object(base.web,'send_message',side_effect=[error,'synthetic-provider']) as send:
                    with self.assertRaises(RuntimeError):self.process()
                    self.process();self.assertEqual(send.call_count,1)
                    self.process(dict(self.message,id='synthetic-next'))
                    self.assertEqual(handler.call_count,1);self.assertIn('not repeated',send.call_args[0][1])
    def test_partial_handler_failure_never_replays_action(self):
        def partial(sender,body):base.database.update_user(sender,state='match_pending');raise RuntimeError('synthetic injected')
        with patch.object(base.web,'handle_message',side_effect=partial) as handler,patch.object(base.web,'send_message',return_value='synthetic-provider') as send:
            with self.assertRaises(RuntimeError):self.process()
            self.process();self.process(dict(self.message,id='synthetic-next'))
            self.assertEqual(handler.call_count,1);self.assertEqual(base.database.get_user(p5.CARE)['state'],'match_pending')
            self.assertIn('not repeated',send.call_args[0][1])
    def test_concurrent_duplicate_webhooks_handle_and_send_once(self):
        with patch.object(base.web,'handle_message',return_value='One synthetic reply') as handler,patch.object(base.web,'send_message',return_value='synthetic-provider') as send:
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:list(pool.map(lambda _:self.process(),range(32)))
            self.assertEqual(handler.call_count,1);self.assertEqual(send.call_count,1)
    def test_navigation_can_leave_failed_recovery_without_replaying_old_screen(self):
        with patch.object(base.web,'handle_message',return_value='New screen') as handler,patch.object(base.web,'send_message',side_effect=[whatsapp.WhatsAppRejected(401,190),'synthetic-provider']) as send:
            with self.assertRaises(RuntimeError):self.process()
            self.process(dict(self.message,id='synthetic-menu',text={'body':'menu'}))
            self.assertEqual(handler.call_count,2);self.assertEqual(self.rows("SELECT count(*) FROM whatsapp_reply_recovery WHERE outcome='superseded'")[0][0],1)
    def test_visible_numbers_and_single_contextual_command_section(self):
        for language in ['English','Malay','Mandarin Chinese','Tamil']:
            base.database.set_language_preference(p5.CARE,language)
            reply=base.handlers.handle_message(p5.CARE,'menu')
            for n in range(1,9):self.assertIn(str(n)+')',reply)
            header={'English':'Type these commands:','Malay':'Taip arahan ini:','Mandarin Chinese':'可输入以下指令：','Tamil':'இந்தக் கட்டளைகளைத் தட்டச்சு செய்யலாம்:'}[language]
            self.assertEqual(reply.count(header),1)
            self.assertNotIn("Type 'resources' for the Resource Hub",reply)
            self.assertIn("'main', 'menu'",reply)
    def test_navigation_aliases_and_resource_back_labels(self):
        for alias in ['main','MAIN.','menu!','main。']:
            base.database.update_user(p5.CARE,state='resources_category_3_0')
            base.handlers.handle_message(p5.CARE,alias)
            self.assertEqual(base.database.get_user(p5.CARE)['state'],'main_menu')
        base.database.update_user(p5.CARE,state='resources_menu')
        reply=base.handlers.handle_message(p5.CARE,'3');self.assertIn('Previous resource menu',reply)
        self.assertIn('Resource Hub',base.handlers.handle_message(p5.CARE,'back'))
    def test_named_verification_approves_atomically_after_explicit_confirmation(self):
        self.rows("UPDATE support_buddy_applications SET status='pending',verified_at=NULL,verified_by=NULL,verified_by_name=NULL,consent_at=CURRENT_TIMESTAMP,consent_text='Synthetic consent' WHERE id=%s",(self.buddy,))
        with patch.object(base.handlers,'ADMIN_PHONE_NUMBERS',frozenset({p5.OUT})),patch.object(base.handlers,'ADMIN_PIN','Synthetic-PIN'):
            base.handlers.handle_message(p5.OUT,'admin login');base.handlers.handle_message(p5.OUT,'Synthetic-PIN')
            base.handlers.handle_message(p5.OUT,'1');base.handlers.handle_message(p5.OUT,'1')
            base.handlers.handle_message(p5.OUT,'3');reply=base.handlers.handle_message(p5.OUT,'Synthetic Administrator')
            self.assertIn('Confirm verification and approve',reply)
            self.assertEqual(base.database.get_admin_application(self.buddy)['status'],'pending')
            base.handlers.handle_message(p5.OUT,'yes');self.assertEqual(base.database.get_admin_application(self.buddy)['status'],'pending')
            reply=base.handlers.handle_message(p5.OUT,'1')
            self.assertIn('verified and approved',reply)
            app=base.database.get_admin_application(self.buddy);self.assertEqual(app['status'],'approved');self.assertEqual(app['verified_by_name'],'Synthetic Administrator')
            self.assertCountEqual([x[0] for x in self.rows('SELECT action FROM admin_review_events WHERE application_id=%s',(self.buddy,))],['verify','approve'])
            base.handlers.handle_message(p5.OUT,'logout');self.assertEqual(base.database.get_user(p5.OUT)['state'],'main_menu')
    def test_recovery_migration_is_idempotent_and_preflights_schema(self):
        for _ in range(2):self.rows((base.ROOT/'reply_recovery_schema.sql').read_text())
        self.rows('ALTER TABLE whatsapp_reply_recovery RENAME COLUMN outcome TO wrong_column')
        with self.assertRaises(Exception):self.rows((base.ROOT/'reply_recovery_schema.sql').read_text())
        self.rows('ALTER TABLE whatsapp_reply_recovery RENAME COLUMN wrong_column TO outcome')
    def test_visible_choice_format_never_changes_saved_user_wording(self):
        from conversation_context import conversation,protect
        from conversation_presentation import render_reply
        exact='1. My own numbered words\n2. Keep these exactly.'
        for language in ['English','Malay','Mandarin Chinese','Tamil']:
            with conversation(language):
                protect(exact)
                text=render_reply(p5.CARE,'Saved:\n'+exact+'\n\n1. Confirm\n2. Cancel')
                self.assertIn(exact,text);self.assertIn('1) Confirm',text)
    def test_all_declared_user_screens_help_and_main_across_four_languages(self):
        from conversation_routing import OPTIONS
        states=sorted(set(OPTIONS)|{'basic_name','basic_languages','basic_other','basic_review','basic_support','basic_time','buddy_directory','directory_detail','resources_rdss_menu','resources_emotional_menu','resources_rdss_financial_0','resources_category_3_0','ai_chat','match_request_name','match_request_message','profile_review_edit','buddy_profile_name','language_selection'})
        checked=0
        for language in ['English','Malay','Mandarin Chinese','Tamil']:
            base.database.set_language_preference(p5.CARE,language)
            for state in states:
                with self.subTest(language=language,state=state):
                    base.database.update_user(p5.CARE,state=state)
                    before=self.rows('SELECT count(*) FROM match_requests')[0][0]
                    help_reply=base.handlers.handle_message(p5.CARE,'help')
                    self.assertEqual(base.database.get_user(p5.CARE)['state'],state)
                    self.assertIn("'menu'",help_reply)
                    self.assertEqual(self.rows('SELECT count(*) FROM match_requests')[0][0],before)
                    base.handlers.handle_message(p5.CARE,'main')
                    expected='main_menu'
                    self.assertEqual(base.database.get_user(p5.CARE)['state'],expected)
                    checked+=2
        self.assertEqual(checked,len(states)*4*2)
    def test_recovery_expiry_clears_private_payload_and_does_not_repeat_old_action(self):
        with patch.object(base.web,'handle_message',return_value='A private synthetic screen') as handler,patch.object(base.web,'send_message',side_effect=[whatsapp.WhatsAppRejected(401,190),'synthetic-provider']) as send:
            with self.assertRaises(RuntimeError):self.process()
            self.rows("UPDATE whatsapp_reply_recovery SET created_at=CURRENT_TIMESTAMP-INTERVAL '25 hours'")
            self.process(dict(self.message,id='synthetic-after-expiry'))
            self.assertEqual(handler.call_count,1);self.assertIn('not repeated',send.call_args[0][1])
            self.assertEqual(self.rows('SELECT count(*) FROM whatsapp_reply_recovery WHERE payload IS NOT NULL')[0][0],0)
    def test_failed_chat_reply_rechecks_permission_before_any_retry(self):
        self.prepare_request();base.database.create_selected_match_request(p5.CARE)
        rid=self.rows('SELECT id FROM match_requests')[0][0]
        import connection_requests as cr
        import match_chat_store as store
        from match_chat import ChatReply
        cr.show_accept_notice(p5.BUD,rid);base.database.respond_to_buddy_request(p5.BUD,rid,'accepted')
        with patch.object(base.web,'handle_message',return_value=ChatReply('Your private chat is ready.',rid,'Chat with your match')) as handler,patch('whatsapp.send_chat_url_button',side_effect=whatsapp.WhatsAppRejected(401,190)) as button,patch('whatsapp.send_message',return_value='synthetic-blocked') as ordinary:
            with self.assertRaises(RuntimeError):self.process()
            store.decide(p5.CARE,rid,'revoked')
            self.process()
            self.assertEqual(handler.call_count,1);self.assertEqual(button.call_count,1)
            self.assertIn('no longer available',ordinary.call_args[0][1])
            self.assertNotIn('wa.me',ordinary.call_args[0][1])
    def test_recovery_cannot_replay_another_senders_reply(self):
        with patch.object(base.web,'handle_message',return_value='Private synthetic reply'),patch.object(base.web,'send_message',side_effect=whatsapp.WhatsAppRejected(401,190)):
            with self.assertRaises(RuntimeError):self.process()
        with patch.object(base.web,'handle_message') as handler,patch.object(base.web,'send_message') as send:
            with self.assertRaises(RuntimeError):self.process(dict(self.message,**{'from':p5.OTHER}))
            handler.assert_not_called();send.assert_not_called()
    def test_changed_application_cannot_be_approved_by_stale_verification(self):
        import admin_verification as verification
        self.rows("UPDATE support_buddy_applications SET status='pending',verified_at=NULL,verified_by_name=NULL,consent_at=CURRENT_TIMESTAMP,consent_text='Synthetic consent' WHERE id=%s",(self.buddy,))
        app=base.database.get_admin_application(self.buddy)
        verification.begin(p5.OUT,app)
        verification.handle(p5.OUT,'Synthetic Administrator','admin_verify_name_'+str(self.buddy))
        self.rows('UPDATE support_buddy_applications SET review_version=review_version+1 WHERE id=%s',(self.buddy,))
        reply=verification.handle(p5.OUT,'1','admin_verify_confirm_'+str(self.buddy))
        self.assertIn('changed since',reply)
        self.assertEqual(base.database.get_admin_application(self.buddy)['status'],'pending')

    def test_buddy_selection_matrix_two_choices_all_languages_flags_and_translation_failures(self):
        import buddy_directory as directory
        import basic_profile
        self.profile(p5.OTHER,'Second Synthetic Buddy','English|Malay')
        self.rows("INSERT INTO support_buddy_applications(sender,display_name,languages,support_types,availability,status,consent,submitted_at,verification_required) VALUES(%s,'Second Synthetic Buddy','English|Malay','Someone to listen','Evening','approved',1,CURRENT_TIMESTAMP,0)",(p5.OTHER,))
        count=0
        for language in ['English','Malay','Mandarin Chinese','Tamil']:
            for flag in ['true','false']:
                for number in ['1','2']:
                    for mode in ['valid','timeout','malformed','missing_choices']:
                        with self.subTest(language=language,flag=flag,choice=number,mode=mode),patch.dict(os.environ,{'COMMUNITY_EXPERIENCE_ENABLED':flag}):
                            base.database.set_language_preference(p5.CARE,language)
                            directory.show(p5.CARE,fresh=True)
                            def translation(source,*args,**kwargs):
                                if mode=='timeout':raise TimeoutError('synthetic')
                                if mode=='malformed':return None
                                if mode=='missing_choices':return 'Options accidentally removed'
                                return source
                            with patch.object(base.chat,'safe_adapt_message',side_effect=translation):
                                reply=base.handlers.handle_message(p5.CARE,number)
                            self.assertEqual(base.database.get_user(p5.CARE)['state'],'directory_detail')
                            self.assertIn('Prepare a connection request',reply)
                            self.assertIn('1)',reply);self.assertEqual(self.rows('SELECT count(*) FROM match_requests')[0][0],0)
                            count+=1
        self.assertEqual(count,64)
    def test_private_reply_content_is_not_retained_for_retry(self):
        secret='Synthetic private admin/profile content, not a real person'
        def handler(sender,body):base.database.update_user(sender,state='profile_menu');return secret
        with patch.object(base.web,'handle_message',side_effect=handler) as action,patch.object(base.web,'send_message',side_effect=[whatsapp.WhatsAppRejected(401,190),'synthetic-provider']) as send:
            with self.assertRaises(RuntimeError):self.process()
            payload=self.rows('SELECT payload::text FROM whatsapp_reply_recovery')[0][0]
            self.assertNotIn(secret,payload)
            self.process();self.assertEqual(action.call_count,1)
            self.assertNotIn(secret,send.call_args[0][1]);self.assertIn('not repeated',send.call_args[0][1])
    def test_pin_can_match_the_new_navigation_alias_without_becoming_navigation(self):
        for value in ['main','logout']:
            with patch.object(base.handlers,'ADMIN_PHONE_NUMBERS',frozenset({p5.OUT})),patch.object(base.handlers,'ADMIN_PIN',value):
                base.handlers.handle_message(p5.OUT,'admin login')
                reply=base.handlers.handle_message(p5.OUT,value)
                self.assertIn('login successful',reply)
                self.assertEqual(base.database.get_user(p5.OUT)['state'],'admin_menu')
                base.handlers.handle_message(p5.OUT,'admin logout')
    def test_resource_details_back_returns_to_the_exact_result_page(self):
        resources.start_search(p5.CARE,'financial')
        base.handlers.handle_message(p5.CARE,'more')
        previous=base.database.get_user(p5.CARE)['state']
        base.handlers.handle_message(p5.CARE,'resource 1')
        self.assertTrue(base.database.get_user(p5.CARE)['state'].startswith('resources_item_'))
        reply=base.handlers.handle_message(p5.CARE,'back')
        self.assertEqual(base.database.get_user(p5.CARE)['state'],previous)
        self.assertIn('Search results',reply)
    def test_non_latin_digits_and_punctuation_work_without_changing_language_preferences(self):
        import basic_profile
        import buddy_directory
        for raw in ['１，３','١،٣','1、3','1, 3']:
            # Arabic comma is a supported input separator too.
            expected=basic_profile.language_set(raw)
            self.assertEqual(expected,'English|Malay')
        for raw in ['1.','1,','1)','１。']:
            buddy_directory.show(p5.CARE,fresh=True)
            base.handlers.handle_message(p5.CARE,raw)
            self.assertEqual(base.database.get_user(p5.CARE)['state'],'directory_detail')
    def test_reapplying_all_release_schemas_preserves_existing_synthetic_records(self):
        before=self.rows('SELECT row_to_json(a)::text FROM support_buddy_applications a ORDER BY id')
        files=['phase2_schema.sql','phase3_schema.sql','phase4_schema.sql','match_chat_schema.sql','notifications_schema.sql','feedback_schema.sql','connection_request_v2_schema.sql','basic_profile_schema.sql','community_schema.sql','reply_recovery_schema.sql']
        for _ in range(2):
            for name in files:self.rows((base.ROOT/name).read_text())
        self.assertEqual(before,self.rows('SELECT row_to_json(a)::text FROM support_buddy_applications a ORDER BY id'))
    def test_long_text_and_emoji_chunks_preserve_every_character(self):
        from delivery_text import parts
        for text in ['A long paragraph. '*900,'🙂'*4000,'中文資源\n\n'*900,'தமிழ் தகவல் '*900,'https://example.com/'+'x'*5000]:
            chunks=parts(text)
            self.assertEqual(''.join(chunks),text)
            self.assertTrue(all(0<len(p.encode('utf-16-le'))//2<=3800 for p in chunks))
    def test_partial_definite_failure_retries_only_the_unsent_text_chunk(self):
        from delivery_text import parts
        text='A synthetic public resource description. '*250
        chunks=parts(text)
        with patch.object(base.web,'handle_message',return_value=text) as handler,patch.object(base.web,'send_message',side_effect=['part-one',whatsapp.WhatsAppRejected(401,190)]+['part-next']*len(chunks)) as send:
            with self.assertRaises(RuntimeError):self.process()
            self.process()
            self.assertEqual(handler.call_count,1)
            self.assertEqual([c.args[1] for c in send.call_args_list],[chunks[0],chunks[1]]+chunks[1:])
    def test_main_menu_substantive_ai_chat_intent_answers_the_original_message(self):
        import test_phase4 as p4
        self.classifier.return_value=p4.decision('ai_chat')
        base.chat.ask_careconnect.return_value='A specific response to feeling tired from caregiving.'
        message='I feel tired after caring for my mum and want someone to listen.'
        base.database.update_user(p5.CARE,state='main_menu')
        reply=base.handlers.handle_message(p5.CARE,message)
        base.chat.ask_careconnect.assert_called_once_with(p5.CARE,message)
        self.assertIn('specific response',reply)
        self.assertNotIn("Tell me what's on your mind",reply)
    def test_natural_back_from_resources_preserves_resource_navigation(self):
        from conversation_routing import go_back
        base.database.update_user(p5.CARE,state='resources_category_3_0')
        reply=go_back(p5.CARE,'resources_category_3_0')
        self.assertIn('Resource Hub',reply)
        self.assertEqual(base.database.get_user(p5.CARE)['state'],'resources_menu')
    def test_wanting_to_be_heard_does_not_abandon_an_existing_chat_or_pending_match(self):
        import test_phase4 as p4
        self.classifier.return_value=p4.decision('find_buddy')
        base.chat.ask_careconnect.return_value='A specific synthetic supportive reply.'
        for state in ['ai_chat','match_pending','matched','buddy_unavailable']:
            for message in ['今天照顾妈妈很累，我只想找人听我说说。','I feel tired and just want someone to listen.','Saya penat menjaga mak. Cuma nak seseorang mendengar.']:
                with self.subTest(state=state,message=message):
                    base.database.update_user(p5.CARE,state=state)
                    reply=base.handlers.handle_message(p5.CARE,message)
                    self.assertEqual(base.database.get_user(p5.CARE)['state'],state)
                    self.assertIn('supportive reply',reply)

    def test_translation_failure_keeps_core_navigation_in_the_selected_language(self):
        from conversation_context import conversation
        from conversation_presentation import render_reply
        for language,label in [('Malay','Menu utama'),('Simplified Chinese','主菜单'),('Traditional Chinese','主選單'),('Tamil','முதன்மை மெனு')]:
            with conversation(language),patch.object(base.chat,'safe_adapt_message',side_effect=TimeoutError('synthetic')):
                reply=render_reply(p5.CARE,"A source reply.\n\nType these commands:\n'back', 'main', 'menu': Main menu\n'help': More commands")
                self.assertIn(label,reply);self.assertIn("'menu'",reply)
                self.assertNotIn('Main menu',reply)
